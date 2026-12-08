"""Origem OLTP, lote e CDC para o lago em Delta (ADR 0002).

Os testes de decodificação não precisam de banco. Os de ponta a ponta precisam de
SIGMA_TESTES_BANCO apontando para um PostgreSQL com wal_level=logical (o `make
testes` sobe assim); sem isso, são pulados.
"""

from __future__ import annotations

import json
import pathlib
import struct
import uuid

import pytest

pytest.importorskip("deltalake")

from aberto import cdc, config, lote  # noqa: E402
from aberto.pgoutput import Decodificador, lsn_numero, lsn_texto  # noqa: E402
from codigos.oltp import carregar_origem as origem  # noqa: E402

RAIZ = pathlib.Path(__file__).resolve().parents[1]
AMOSTRA = RAIZ / "testes" / "dados" / "amostra" / "estoque"


# --- decodificação do pgoutput ----------------------------------------------------

def _s(texto: str) -> bytes:
    return texto.encode() + b"\x00"


def _tupla(*valores: str | None) -> bytes:
    corpo = struct.pack("!h", len(valores))
    for v in valores:
        corpo += b"n" if v is None else b"t" + struct.pack("!i", len(v.encode())) + v.encode()
    return corpo


RELACAO = (b"R" + struct.pack("!I", 16400) + _s("public") + _s("material") + b"f"
           + struct.pack("!h", 2)
           + struct.pack("!b", 1) + _s("id_material") + struct.pack("!Ii", 23, -1)
           + struct.pack("!b", 0) + _s("descricao") + struct.pack("!Ii", 25, -1))


def test_decodifica_relation_insert_update_delete():
    d = Decodificador()
    relacao = d.decodificar(RELACAO)["relacao"]
    assert relacao.nome == "public.material" and relacao.identidade == "f"
    assert [c.nome for c in relacao.colunas if c.chave] == ["id_material"]

    ins = d.decodificar(b"I" + struct.pack("!I", 16400) + b"N" + _tupla("7", "CANETA"))
    assert ins["tipo"] == "insert" and ins["depois"] == {"id_material": "7", "descricao": "CANETA"}

    upd = d.decodificar(b"U" + struct.pack("!I", 16400) + b"O" + _tupla("7", "CANETA")
                        + b"N" + _tupla("7", "CANETA AZUL"))
    assert upd["antes"]["descricao"] == "CANETA" and upd["depois"]["descricao"] == "CANETA AZUL"

    dele = d.decodificar(b"D" + struct.pack("!I", 16400) + b"O" + _tupla("7", None))
    assert dele["tipo"] == "delete" and dele["antes"] == {"id_material": "7", "descricao": None}


def test_decodifica_begin_commit_e_lsn():
    d = Decodificador()
    begin = d.decodificar(b"B" + struct.pack("!QqI", 0x1B09278, 0, 99))
    assert begin["xid"] == 99 and begin["commit_em"].year == 2000
    commit = d.decodificar(b"C" + struct.pack("!bQQq", 0, 0x1B09278, 0x1B092A8, 0))
    assert commit["lsn_fim"] == 0x1B092A8
    assert lsn_texto(0x1B092A8) == "0/1B092A8" and lsn_numero("0/1B092A8") == 0x1B092A8


def test_update_com_toast_nao_alterado_usa_o_valor_antigo():
    d = Decodificador()
    d.decodificar(RELACAO)
    upd = d.decodificar(b"U" + struct.pack("!I", 16400) + b"O" + _tupla("7", "TEXTO LONGO")
                        + b"N" + struct.pack("!h", 2) + b"t" + struct.pack("!i", 1) + b"8" + b"u")
    assert upd["depois"] == {"id_material": "8", "descricao": "TEXTO LONGO"}


# --- limpeza da origem --------------------------------------------------------------

@pytest.mark.parametrize("bruto, esperado", [
    ("R$            21,90", "21.90"), ("R$ 1.234,56", "1234.56"), ("120", "120"), ("", None), (None, None),
])
def test_numero_brasileiro(bruto, esperado):
    valor = origem.numero_brasileiro(bruto)
    assert (str(valor) if valor is not None else None) == esperado


def test_limpar_descricao_desfaz_html_e_caixa():
    assert origem.limpar_descricao("caneta  esferogr&aacute;fica ") == "CANETA ESFEROGRÁFICA"


def test_validar_recusa_preco_negativo_e_material_vazio():
    assert origem.validar({"material": "X", "almoxarifado": "C", "saldo": "1", "preco": "-1,00"})[1] == "preço negativo"
    assert origem.validar({"material": " ", "almoxarifado": "C", "saldo": "1"})[1] == "material vazio"


# --- ponta a ponta ------------------------------------------------------------------

@pytest.fixture
def ambiente(banco, tmp_path, monkeypatch):
    import psycopg

    with psycopg.connect(banco) as conn:
        if conn.execute("SHOW wal_level").fetchone()[0] != "logical":
            pytest.skip("o PostgreSQL de teste precisa de wal_level=logical")
        conn.execute((RAIZ / "db" / "migrations" / "ddl.sql").read_text(encoding="utf-8"))
        for arquivo in sorted(AMOSTRA.glob("*.json")):
            mes, ano = arquivo.stem.split("-")[-2:]
            conteudo = arquivo.read_text(encoding="utf-8-sig")
            conn.execute(
                "INSERT INTO raw.estoque (dado_bruto, hash_do_arquivo, mes_de_referencia, ano_de_referencia) "
                "VALUES (%s::jsonb, md5(%s) || md5(%s), %s, %s)",
                (conteudo, conteudo, arquivo.name, int(mes), int(ano)))
    slot = f"sigma_teste_{uuid.uuid4().hex[:8]}"
    monkeypatch.setenv("SIGMA_DSN", banco)
    monkeypatch.setenv("LAGO_DIR", str(tmp_path / "lago"))
    monkeypatch.setenv("CDC_SLOT", slot)
    yield banco
    with psycopg.connect(banco, autocommit=True) as conn:
        conn.execute("SELECT pg_drop_replication_slot(slot_name) FROM pg_replication_slots "
                     "WHERE slot_name = %s", (slot,))


def test_origem_lote_e_cdc_ponta_a_ponta(ambiente):
    import psycopg
    from deltalake import DeltaTable

    with psycopg.connect(ambiente) as conn:
        assert origem.carregar_origem(conn)["arquivos"] == 2
        assert origem.carregar_origem(conn)["arquivos"] == 0          # idempotente

    primeiro = lote.executar()
    assert primeiro["meses_gravados"] == ["2025-11", "2025-12"]
    assert lote.executar()["meses_gravados"] == []                    # reprocessar não regrava

    cdc.executar()                                                     # cria slot e foto inicial
    with psycopg.connect(ambiente, autocommit=True) as conn:
        alteradas = [
            conn.execute("UPDATE public.material SET descricao = descricao || ' X' "
                         "WHERE id_material = 1").rowcount,
            conn.execute("UPDATE public.estoque_saldo SET saldo = saldo + 1 "
                         "WHERE data_referencia = '2025-12-01' AND id_material = 1").rowcount,
            conn.execute("DELETE FROM public.estoque_saldo WHERE data_referencia = '2025-11-01' "
                         "AND id_material = 2").rowcount,  # material 2 está nos dois almoxarifados
        ]

    cdc.executar(avancar=False)                                        # grava sem avançar
    repetido = cdc.executar()                                          # lê de novo as mesmas
    assert repetido["mudancas"] == sum(alteradas) and repetido["gravadas_no_changelog"] == 0
    mudancas = DeltaTable(config.caminho("cdc", "mudancas")).to_pyarrow_dataset().to_table().to_pylist()
    assert len(mudancas) == sum(alteradas)                             # nada duplicado
    assert sorted(m["operacao"] for m in mudancas) == ["DELETE"] * alteradas[2] + ["UPDATE"] * 2
    renomeio = next(m for m in mudancas if m["tabela"] == "material")
    assert json.loads(renomeio["depois"])["descricao"].endswith(" X")
    assert not json.loads(renomeio["antes"])["descricao"].endswith(" X")

    assert cdc.conferir()                                              # espelho == origem
    assert sorted(lote.executar()["meses_gravados"]) == ["2025-11", "2025-12"]
