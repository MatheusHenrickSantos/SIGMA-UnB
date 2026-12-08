"""Demonstração do CDC: altera linhas na origem e mostra o efeito no lago.

Passos (cada um imprime o que aconteceu):

1. Sincroniza lote e CDC, para partir de um lago em dia.
2. Escolhe um material com saldo no mês mais recente e mostra a linha no espelho.
3. Na origem, numa transação: renomeia o material (cadastro muda de estado) e soma
   10 ao saldo dele. Noutra: cria um almoxarifado e, numa terceira, apaga-o.
4. Roda o CDC SEM avançar o slot (simula o processo caindo depois de gravar).
5. Roda o CDC de novo: as mesmas transações voltam, o MERGE descarta as repetidas.
6. Mostra o changelog dessas transações e o espelho depois da mudança.
7. Roda o lote duas vezes: a 1ª regrava só o mês alterado; a 2ª não grava nada.
8. Desfaz as mudanças na origem (a não ser com --manter) e sincroniza de novo.

Uso: python -m aberto demonstrar [--manter]
"""

from __future__ import annotations

import json

import pyarrow.compute as pc
from deltalake import DeltaTable

from . import cdc, config, lote

DEMO = "DEMO CDC"


def _titulo(texto: str) -> None:
    print(f"\n=== {texto} ===")


def _linhas_espelho(tabela: str, coluna: str, valor) -> list[dict]:
    dados = DeltaTable(config.caminho("espelho", tabela)).to_pyarrow_dataset().to_table()
    return dados.filter(pc.equal(dados[coluna], valor)).to_pylist()


def _mostrar(linhas: list[dict], campos: list[str]) -> None:
    if not linhas:
        print("  (nenhuma linha)")
    for linha in linhas:
        print("  " + ", ".join(f"{c}={linha.get(c)}" for c in campos))


def executar(manter: bool = False) -> None:
    _titulo("1. Sincronizando lote e CDC")
    lote.executar()
    cdc.executar()

    with config.conectar(autocommit=True) as conn:
        alvo = conn.execute(
            """
            SELECT e.id_material, m.descricao, e.id_almoxarifado, e.data_referencia, e.saldo
              FROM public.estoque_saldo e JOIN public.material m USING (id_material)
             WHERE e.data_referencia = (SELECT max(data_referencia) FROM public.estoque_saldo)
             ORDER BY e.id_material, e.id_almoxarifado LIMIT 1
            """
        ).fetchone()
        if alvo is None:
            raise SystemExit("A origem está vazia: rode a ingestão e `python -m codigos.oltp.carregar_origem`.")
        id_material, descricao, id_almox, mes, saldo = alvo

        _titulo(f"2. Antes: material {id_material} no espelho")
        _mostrar(_linhas_espelho("material", "id_material", id_material), ["id_material", "descricao"])
        _mostrar([l for l in _linhas_espelho("estoque_saldo", "id_material", id_material)
                  if l["data_referencia"] == mes], ["id_almoxarifado", "data_referencia", "saldo"])

        _titulo("3. Alterando a origem (3 transações)")
        nova_descricao = f"{descricao} [{DEMO}]"
        with conn.transaction():
            conn.execute("UPDATE public.material SET descricao = %s, atualizado_em = now() "
                         "WHERE id_material = %s", (nova_descricao, id_material))
            conn.execute("UPDATE public.estoque_saldo SET saldo = saldo + 10, carregado_em = now() "
                         "WHERE id_material = %s AND id_almoxarifado = %s AND data_referencia = %s",
                         (id_material, id_almox, mes))
        print(f"  tx 1: material {id_material} renomeado; saldo {saldo} -> {saldo + 10} em {mes}")
        id_novo = conn.execute("INSERT INTO public.almoxarifado (nome) VALUES (%s) "
                               "RETURNING id_almoxarifado", (DEMO,)).fetchone()[0]
        print(f"  tx 2: almoxarifado {id_novo} '{DEMO}' criado")
        conn.execute("DELETE FROM public.almoxarifado WHERE id_almoxarifado = %s", (id_novo,))
        print(f"  tx 3: almoxarifado {id_novo} apagado")

    _titulo("4. CDC sem avançar o slot (simula queda depois de gravar)")
    cdc.executar(avancar=False)
    _titulo("5. CDC de novo: as mesmas transações voltam e não duplicam")
    cdc.executar()

    _titulo("6. Changelog dessas transações (dados/lago/cdc/mudancas)")
    mudancas = DeltaTable(config.caminho("cdc", "mudancas")).to_pyarrow_dataset().to_table()
    recentes = sorted(mudancas.to_pylist(), key=lambda m: (m["lsn_commit"], m["ordem"]))[-4:]
    for m in recentes:
        depois = json.loads(m["depois"]) if m["depois"] else None
        antes = json.loads(m["antes"]) if m["antes"] else None
        resumo = {k: (antes or {}).get(k) for k in ("descricao", "saldo", "nome") if antes and k in antes}
        novo = {k: (depois or {}).get(k) for k in ("descricao", "saldo", "nome") if depois and k in depois}
        print(f"  {m['lsn_commit_texto']} #{m['ordem']} {m['operacao']:<6} {m['tabela']:<13} "
              f"chave={m['chave']} antes={resumo or '-'} depois={novo or '-'}")
    print("  Depois, no espelho:")
    _mostrar(_linhas_espelho("material", "id_material", id_material), ["id_material", "descricao"])
    _mostrar([l for l in _linhas_espelho("estoque_saldo", "id_material", id_material)
              if l["data_referencia"] == mes], ["id_almoxarifado", "data_referencia", "saldo"])
    print(f"  almoxarifado {id_novo} no espelho: {len(_linhas_espelho('almoxarifado', 'id_almoxarifado', id_novo))} linha(s) (foi apagado)")

    _titulo("7. Lote: regrava só o mês alterado; a 2ª execução não grava nada")
    lote.executar()
    lote.executar()

    if manter:
        print("\n--manter: as mudanças ficaram na origem.")
        return
    _titulo("8. Desfazendo as mudanças na origem")
    with config.conectar(autocommit=True) as conn, conn.transaction():
        conn.execute("UPDATE public.material SET descricao = %s WHERE id_material = %s",
                     (descricao, id_material))
        conn.execute("UPDATE public.estoque_saldo SET saldo = %s WHERE id_material = %s "
                     "AND id_almoxarifado = %s AND data_referencia = %s",
                     (saldo, id_material, id_almox, mes))
    cdc.executar()
    lote.executar()
