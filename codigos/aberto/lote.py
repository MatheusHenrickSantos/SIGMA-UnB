"""Ingestão em lote: origem OLTP -> lago em Delta Lake (Parquet ZSTD).

Primeiro dos dois caminhos até o armazenamento analítico em formato aberto (ADR 0002).
Lê a origem numa transação REPEATABLE READ (uma foto consistente) e grava:

    dados/lago/origem/estoque_saldo   particionado por ano; uma linha por
                                      (material, almoxarifado, mês)
    dados/lago/origem/material        cadastro inteiro (pequeno, reescrito se mudou)
    dados/lago/origem/almoxarifado    idem
    dados/lago/controle/lote_meses    impressão digital de cada mês já gravado

Semântica de entrega: cada execução grava só os meses cuja impressão digital
(número de linhas e md5 do conteúdo) difere do que já está no lago, e os reescreve
inteiros com `overwrite` + `predicate` (replaceWhere). Reprocessar não muda o
resultado: sem mudança na origem, nenhum mês é reescrito; com mudança, o mês inteiro
é trocado numa única transação Delta. Um mês publicado com atraso (por exemplo,
08/2022 chegando em 2026) aparece como mês novo e é gravado; um mês republicado
aparece com impressão diferente e é regravado. Não há janela fixa a perder.

Uso:
    python -m aberto lote               # só o que mudou
    python -m aberto lote --completo    # reescreve todos os meses
    python -m aberto lote --meses 2022-08,2022-09
"""

from __future__ import annotations

from datetime import datetime, timezone

import psycopg
import pyarrow as pa
import pyarrow.compute as pc
from deltalake import CommitProperties, DeltaTable, write_deltalake
from deltalake.exceptions import TableNotFoundError

from . import config
from .tipos import esquema_arrow

TABELA_FATO = "estoque_saldo"
CADASTROS = ("material", "almoxarifado")


def colunas_da_tabela(conn, tabela: str, esquema: str = "public") -> list[tuple[str, int, int]]:
    return conn.execute(
        """
        SELECT a.attname, a.atttypid::int, a.atttypmod
          FROM pg_attribute a
         WHERE a.attrelid = (quote_ident(%s) || '.' || quote_ident(%s))::regclass
           AND a.attnum > 0 AND NOT a.attisdropped
         ORDER BY a.attnum
        """,
        (esquema, tabela),
    ).fetchall()


def ler_tabela(conn, tabela: str, onde: str = "", parametros: tuple = ()) -> pa.Table:
    colunas = colunas_da_tabela(conn, tabela)
    esquema = esquema_arrow(colunas)
    nomes = ", ".join(f'"{c[0]}"' for c in colunas)
    linhas = conn.execute(f"SELECT {nomes} FROM public.{tabela} {onde}", parametros).fetchall()
    if not linhas:
        return esquema.empty_table()
    por_coluna = list(zip(*linhas))
    return pa.table([pa.array(list(v), type=campo.type) for v, campo in zip(por_coluna, esquema)],
                    schema=esquema)


def abrir(caminho: str) -> DeltaTable | None:
    try:
        return DeltaTable(caminho)
    except TableNotFoundError:
        return None


def _metadados(lsn: str, motivo: str) -> CommitProperties:
    return CommitProperties(custom_metadata={"sigma.origem_lsn": lsn, "sigma.motivo": motivo})


def impressoes_da_origem(conn) -> dict[str, tuple]:
    """Por mês: (linhas, md5 do conteúdo). Qualquer mudança em qualquer coluna muda o md5."""
    linhas = conn.execute(
        """
        SELECT to_char(e.data_referencia, 'YYYY-MM'), count(*),
               md5(string_agg(e::text, '|' ORDER BY e.id_material, e.id_almoxarifado))
          FROM public.estoque_saldo AS e
         GROUP BY 1
        """
    ).fetchall()
    return {mes: (n, assinatura) for mes, n, assinatura in linhas}


def impressoes_do_lago() -> dict[str, tuple]:
    tabela = abrir(config.caminho("controle", "lote_meses"))
    if tabela is None:
        return {}
    dados = tabela.to_pyarrow_dataset().to_table().to_pylist()
    # controle de outra versão (sem md5) = nada conhecido: regrava tudo
    return {d["mes"]: (d["linhas"], d.get("md5")) for d in dados}


def gravar_cadastro(conn, tabela: str, lsn: str) -> bool:
    destino = config.caminho("origem", tabela)
    novo = ler_tabela(conn, tabela)
    atual = abrir(destino)
    if atual is not None:
        chave = config.TABELAS[tabela][0]
        antigo = atual.to_pyarrow_dataset().to_table().sort_by(chave)
        if antigo.schema == novo.schema and antigo.equals(novo.sort_by(chave)):
            return False
    write_deltalake(destino, novo, mode="overwrite", schema_mode="overwrite",
                    writer_properties=config.propriedades_escrita(),
                    commit_properties=_metadados(lsn, "cadastro"))
    return True


def gravar_meses(conn, meses: list[str], lsn: str) -> int:
    if not meses:
        return 0
    destino = config.caminho("origem", TABELA_FATO)
    dados = ler_tabela(conn, TABELA_FATO,
                       "WHERE to_char(data_referencia, 'YYYY-MM') = ANY(%s)", (meses,))
    extraido = datetime.now(timezone.utc)
    datas = dados.column("data_referencia")
    dados = (dados
             .append_column("ano", pc.cast(pc.year(datas), pa.int32()))
             .append_column("mes", pc.strftime(datas, format="%Y-%m"))
             .append_column("extraido_em", pa.array([extraido] * dados.num_rows,
                                                    type=pa.timestamp("us", tz="UTC"))))
    lista = ", ".join(f"'{m}'" for m in sorted(meses))
    existe = abrir(destino) is not None
    write_deltalake(
        destino, dados, mode="overwrite", partition_by=["ano"],
        predicate=f"mes IN ({lista})" if existe else None,
        writer_properties=config.propriedades_escrita(),
        commit_properties=_metadados(lsn, f"meses {lista}"),
    )
    return dados.num_rows


def apagar_meses(meses: list[str]) -> None:
    tabela = abrir(config.caminho("origem", TABELA_FATO))
    if tabela is not None and meses:
        lista = ", ".join(f"'{m}'" for m in sorted(meses))
        tabela.delete(f"mes IN ({lista})")


def gravar_controle(impressoes: dict[str, tuple]) -> None:
    meses = sorted(impressoes)
    tabela = pa.table({
        "mes": meses,
        "linhas": pa.array([impressoes[m][0] for m in meses], type=pa.int64()),
        "md5": [impressoes[m][1] for m in meses],
        "gravado_em": pa.array([datetime.now(timezone.utc)] * len(meses),
                               type=pa.timestamp("us", tz="UTC")),
    })
    write_deltalake(config.caminho("controle", "lote_meses"), tabela, mode="overwrite",
                    schema_mode="overwrite", writer_properties=config.propriedades_escrita())


def executar(completo: bool = False, meses_forcados: list[str] | None = None) -> dict:
    with config.conectar() as conn:
        # Uma foto consistente da origem: todas as leituras veem o mesmo instante.
        conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
        conn.read_only = True
        lsn = conn.execute("SELECT pg_current_wal_lsn()::text").fetchone()[0]
        origem = impressoes_da_origem(conn)
        lago = impressoes_do_lago()

        if completo:
            a_gravar = sorted(origem)
        else:
            a_gravar = sorted(m for m, imp in origem.items() if lago.get(m) != imp)
        for mes in meses_forcados or []:
            if mes in origem and mes not in a_gravar:
                a_gravar.append(mes)
        a_apagar = sorted(set(lago) - set(origem))

        cadastros = [t for t in CADASTROS if gravar_cadastro(conn, t, lsn)]
        linhas = gravar_meses(conn, a_gravar, lsn)
        apagar_meses(a_apagar)
        if a_gravar or a_apagar or not lago:
            gravar_controle(origem)

    resumo = {"lsn": lsn, "meses_gravados": a_gravar, "linhas": linhas,
              "meses_apagados": a_apagar, "cadastros_regravados": cadastros}
    print(f"Lote em {config.lago()} (origem no LSN {lsn}): "
          f"{len(a_gravar)} mês(es) gravado(s) ({linhas} linhas), "
          f"{len(a_apagar)} apagado(s), cadastros regravados: {', '.join(cadastros) or 'nenhum'}.")
    if a_gravar:
        print("  meses: " + ", ".join(a_gravar))
    return resumo
