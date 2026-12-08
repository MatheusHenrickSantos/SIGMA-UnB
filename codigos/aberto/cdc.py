"""Captura de mudanças (CDC) da origem OLTP por decodificação lógica -> Delta Lake.

Segundo caminho até o lago (ADR 0002), de natureza diferente do lote: em vez de
reler a origem, lê do WAL do PostgreSQL cada INSERT, UPDATE, DELETE e TRUNCATE
confirmado nas tabelas da publicação `sigma_cdc` (V14) e grava:

    dados/lago/cdc/mudancas         changelog append-only, particionado por tabela:
                                    uma linha por mudança, com o antes e o depois
    dados/lago/espelho/<tabela>     estado atual de cada tabela, mantido por MERGE

Como funciona:

1. Na primeira execução cria o slot de replicação lógica (plugin pgoutput, nativo do
   PostgreSQL) e, logo depois, tira a foto inicial do espelho. Mudanças entre o slot
   e a foto são reaplicadas depois; como cada mudança traz a linha inteira
   (REPLICA IDENTITY FULL), reaplicar converge para o mesmo estado.
2. Lê as mudanças com pg_logical_slot_PEEK_binary_changes: ler não consome.
3. Grava o changelog com MERGE ... WHEN NOT MATCHED INSERT pela chave
   (lsn_commit, ordem) e aplica ao espelho, por chave primária.
4. Só então avança o slot (pg_replication_slot_advance) até o fim do último commit lido.

Semântica de entrega: pelo menos uma vez na leitura (se o processo cair entre o
passo 3 e o 4, as mesmas transações voltam na próxima leitura) e efetivamente uma
vez no lago (o MERGE pela chave descarta a repetição). A posição fica no próprio
servidor (confirmed_flush_lsn do slot), não num arquivo local.

Uso:
    python -m aberto cdc                    # lê tudo o que houver e termina
    python -m aberto cdc --continuo 30      # fica lendo a cada 30 s
    python -m aberto cdc --sem-avancar      # grava e NÃO avança o slot (simula queda)
    python -m aberto cdc --remover          # apaga o slot (o WAL deixa de ser retido)
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone

import pyarrow as pa
from deltalake import CommitProperties, DeltaTable, write_deltalake

from . import config
from .lote import abrir, ler_tabela
from .pgoutput import Decodificador, lsn_texto
from .tipos import converter, esquema_arrow

ESQUEMA_MUDANCAS = pa.schema([
    ("tabela", pa.string()),
    ("operacao", pa.string()),           # INSERT, UPDATE, DELETE, TRUNCATE
    ("lsn_commit", pa.int64()),
    ("lsn_commit_texto", pa.string()),
    ("ordem", pa.int32()),               # posição da mudança dentro da transação
    ("xid", pa.int64()),
    ("commit_em", pa.timestamp("us", tz="UTC")),
    ("chave", pa.string()),              # JSON com a chave primária
    ("antes", pa.string()),              # JSON da linha antes (UPDATE/DELETE)
    ("depois", pa.string()),             # JSON da linha depois (INSERT/UPDATE)
    ("capturado_em", pa.timestamp("us", tz="UTC")),
])


def _verificar_servidor(conn) -> None:
    wal = conn.execute("SHOW wal_level").fetchone()[0]
    if wal != "logical":
        raise SystemExit(
            f"wal_level = {wal}; o CDC precisa de wal_level=logical "
            "(o serviço db do docker-compose.yml já liga; reinicie o db).")
    existe = conn.execute("SELECT 1 FROM pg_publication WHERE pubname = %s",
                          (config.publicacao(),)).fetchone()
    if not existe:
        raise SystemExit(f"publicação {config.publicacao()} não existe; rode as migrações (V14).")


def _garantir_slot(conn) -> bool:
    """Cria o slot se não existir. Devolve True se criou agora."""
    if conn.execute("SELECT 1 FROM pg_replication_slots WHERE slot_name = %s",
                    (config.slot(),)).fetchone():
        return False
    lsn = conn.execute("SELECT lsn::text FROM pg_create_logical_replication_slot(%s, 'pgoutput')",
                       (config.slot(),)).fetchone()[0]
    print(f"Slot {config.slot()} criado no LSN {lsn}.")
    return True


def _foto_inicial(conn, tabelas: list[str]) -> None:
    for tabela in tabelas:
        dados = ler_tabela(conn, tabela)
        write_deltalake(config.caminho("espelho", tabela), dados, mode="overwrite",
                        schema_mode="overwrite", writer_properties=config.propriedades_escrita(),
                        commit_properties=CommitProperties(
                            custom_metadata={"sigma.motivo": "foto inicial do CDC"}))
        print(f"Foto inicial do espelho de {tabela}: {dados.num_rows} linhas.")


def _ler_mudancas(conn, limite: int) -> list[tuple[str, bytes]]:
    return conn.execute(
        "SELECT lsn::text, data FROM pg_logical_slot_peek_binary_changes("
        "%s, NULL, %s, 'proto_version', '1', 'publication_names', %s)",
        (config.slot(), limite, config.publicacao()),
    ).fetchall()


def _json(valores: dict | None) -> str | None:
    return None if valores is None else json.dumps(valores, ensure_ascii=False, sort_keys=True)


def decodificar(linhas: list[tuple[str, bytes]]) -> tuple[list[dict], int | None]:
    """Mensagens pgoutput -> lista de mudanças e o LSN do fim do último commit."""
    decodificador = Decodificador()
    mudancas: list[dict] = []
    pendentes: list[dict] = []
    xid = commit_em = None
    fim = None
    for _lsn, dados in linhas:
        msg = decodificador.decodificar(bytes(dados))
        tipo = msg["tipo"]
        if tipo == "begin":
            xid, commit_em, pendentes = msg["xid"], msg["commit_em"], []
        elif tipo in ("insert", "update", "delete"):
            relacao = msg["relacao"]
            linha = msg["depois"] if msg["depois"] is not None else msg["antes"]
            chaves = config.TABELAS.get(relacao.tabela) or [c.nome for c in relacao.colunas if c.chave]
            pendentes.append({
                "tabela": relacao.tabela, "operacao": tipo.upper(), "relacao": relacao,
                "chave": {k: linha.get(k) for k in chaves},
                "antes": msg["antes"], "depois": msg["depois"],
            })
        elif tipo == "truncate":
            for relacao in msg["relacoes"]:
                pendentes.append({"tabela": relacao.tabela, "operacao": "TRUNCATE",
                                  "relacao": relacao, "chave": None, "antes": None, "depois": None})
        elif tipo == "commit":
            for ordem, m in enumerate(pendentes):
                m.update(lsn_commit=msg["lsn_commit"], ordem=ordem, xid=xid, commit_em=commit_em)
            mudancas.extend(pendentes)
            pendentes, fim = [], msg["lsn_fim"]
    return mudancas, fim


def gravar_changelog(mudancas: list[dict]) -> int:
    if not mudancas:
        return 0
    agora = datetime.now(timezone.utc)
    origem = pa.Table.from_pylist([{
        "tabela": m["tabela"], "operacao": m["operacao"], "lsn_commit": m["lsn_commit"],
        "lsn_commit_texto": lsn_texto(m["lsn_commit"]), "ordem": m["ordem"], "xid": m["xid"],
        "commit_em": m["commit_em"], "chave": _json(m["chave"]), "antes": _json(m["antes"]),
        "depois": _json(m["depois"]), "capturado_em": agora,
    } for m in mudancas], schema=ESQUEMA_MUDANCAS)
    destino = config.caminho("cdc", "mudancas")
    tabela = abrir(destino)
    if tabela is None:
        write_deltalake(destino, origem, partition_by=["tabela"],
                        writer_properties=config.propriedades_escrita())
        return origem.num_rows
    resultado = (tabela.merge(origem, predicate="t.lsn_commit = s.lsn_commit AND t.ordem = s.ordem "
                                                "AND t.tabela = s.tabela",
                              source_alias="s", target_alias="t",
                              writer_properties=config.propriedades_escrita())
                 .when_not_matched_insert_all().execute())
    return int(resultado.get("num_target_rows_inserted", 0))


def _aplicar(tabela: str, relacao, ultimas: dict[tuple, dict]) -> None:
    """Aplica ao espelho a última mudança de cada chave (upsert ou delete)."""
    if not ultimas:
        return
    colunas = [(c.nome, c.tipo_oid, c.typmod) for c in relacao.colunas]
    esquema = esquema_arrow(colunas)
    linhas = []
    for mudanca in ultimas.values():
        apagar = mudanca["operacao"] == "DELETE"
        valores = mudanca["antes"] if apagar else mudanca["depois"]
        linha = {campo.name: converter(valores.get(campo.name), campo.type) for campo in esquema}
        linha["_op"] = "D" if apagar else "U"
        linhas.append(linha)
    origem = pa.Table.from_pylist(linhas, schema=esquema.append(pa.field("_op", pa.string())))
    chaves = config.TABELAS.get(tabela) or [c.nome for c in relacao.colunas if c.chave]
    predicado = " AND ".join(f"t.{k} = s.{k}" for k in chaves)
    atribuicoes = {campo.name: f"s.{campo.name}" for campo in esquema}
    (DeltaTable(config.caminho("espelho", tabela))
     .merge(origem, predicate=predicado, source_alias="s", target_alias="t",
            writer_properties=config.propriedades_escrita())
     .when_matched_delete(predicate="s._op = 'D'")
     .when_matched_update(updates=atribuicoes, predicate="s._op = 'U'")
     .when_not_matched_insert(updates=atribuicoes, predicate="s._op = 'U'")
     .execute())


def aplicar_espelho(mudancas: list[dict]) -> None:
    pendentes: dict[str, dict[tuple, dict]] = {}
    relacoes: dict[str, object] = {}
    for m in mudancas:
        tabela = m["tabela"]
        if m["operacao"] == "TRUNCATE":
            _aplicar(tabela, relacoes.get(tabela), pendentes.pop(tabela, {}))
            espelho = abrir(config.caminho("espelho", tabela))
            if espelho is not None:
                espelho.delete()
            continue
        relacoes[tabela] = m["relacao"]
        chave = tuple(sorted(m["chave"].items()))
        pendentes.setdefault(tabela, {})[chave] = m
    for tabela, ultimas in pendentes.items():
        _aplicar(tabela, relacoes[tabela], ultimas)


def retido(conn) -> str:
    linha = conn.execute(
        "SELECT confirmed_flush_lsn::text, "
        "pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) "
        "FROM pg_replication_slots WHERE slot_name = %s", (config.slot(),)).fetchone()
    return f"slot em {linha[0]}, WAL retido {linha[1]}" if linha else "sem slot"


def remover() -> None:
    with config.conectar(autocommit=True) as conn:
        if conn.execute("SELECT 1 FROM pg_replication_slots WHERE slot_name = %s",
                        (config.slot(),)).fetchone():
            conn.execute("SELECT pg_drop_replication_slot(%s)", (config.slot(),))
            print(f"Slot {config.slot()} removido. O espelho será refeito na próxima execução.")
        else:
            print("Nenhum slot para remover.")


def executar(continuo: int | None = None, limite: int = 5000, avancar: bool = True) -> dict:
    total = {"transacoes_lidas": 0, "mudancas": 0, "gravadas_no_changelog": 0}
    with config.conectar(autocommit=True) as conn:
        _verificar_servidor(conn)
        novo = _garantir_slot(conn)
        sem_espelho = [t for t in config.TABELAS if abrir(config.caminho("espelho", t)) is None]
        if novo or sem_espelho:
            _foto_inicial(conn, list(config.TABELAS) if novo else sem_espelho)

        while True:
            linhas = _ler_mudancas(conn, limite)
            mudancas, fim = decodificar(linhas)
            if fim is not None:
                gravadas = gravar_changelog(mudancas)
                aplicar_espelho(mudancas)
                total["transacoes_lidas"] += sum(1 for _, d in linhas if bytes(d[:1]) == b"C")
                total["mudancas"] += len(mudancas)
                total["gravadas_no_changelog"] += gravadas
                print(f"{len(mudancas)} mudança(s) lida(s) até {lsn_texto(fim)}; "
                      f"{gravadas} nova(s) no changelog (repetidas descartadas: {len(mudancas) - gravadas}).")
                if not avancar:
                    print("--sem-avancar: o slot NÃO foi avançado; a próxima leitura repete estas transações.")
                    break
                conn.execute("SELECT pg_replication_slot_advance(%s, %s::pg_lsn)",
                             (config.slot(), lsn_texto(fim)))
                continue
            if continuo is None:
                break
            time.sleep(continuo)
        print(f"CDC: {total['mudancas']} mudança(s), {total['gravadas_no_changelog']} nova(s) no lago; "
              f"{retido(conn)}.")
    return total


def conferir() -> bool:
    """Compara o espelho com a origem, linha a linha. True se iguais."""
    iguais = True
    with config.conectar() as conn:
        for tabela, chaves in config.TABELAS.items():
            origem = ler_tabela(conn, tabela).sort_by([(k, "ascending") for k in chaves])
            espelho = (DeltaTable(config.caminho("espelho", tabela)).to_pyarrow_dataset().to_table()
                       .select(origem.column_names).cast(origem.schema)
                       .sort_by([(k, "ascending") for k in chaves]))
            ok = origem.equals(espelho)
            iguais &= ok
            print(f"{tabela:<14} origem {origem.num_rows:>6}  espelho {espelho.num_rows:>6}  "
                  f"{'iguais' if ok else 'DIFERENTES'}")
    return iguais
