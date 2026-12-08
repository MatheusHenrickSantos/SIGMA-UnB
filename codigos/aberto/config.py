"""Configuração da camada aberta: onde fica o lago, como conectar, nomes do CDC.

Variáveis de ambiente (todas com padrão):

    LAGO_DIR          pasta do lago Delta (padrão: <repositório>/dados/lago; no compose, /app/dados/lago)
    CDC_SLOT          slot de replicação lógica (padrão: sigma_cdc)
    CDC_PUBLICACAO    publicação criada pela V14 (padrão: sigma_cdc)
    SIGMA_DSN         string de conexão completa; se vazia, usa HOST_DO_BANCO etc.
"""

from __future__ import annotations

import os
from pathlib import Path

import psycopg
from deltalake import WriterProperties

RAIZ = Path(__file__).resolve().parents[2]

# Tabelas da origem levadas ao lago, com a chave primária de cada uma.
TABELAS = {
    "almoxarifado": ("id_almoxarifado",),
    "material": ("id_material",),
    "estoque_saldo": ("id_material", "id_almoxarifado", "data_referencia"),
}


def lago() -> Path:
    return Path(os.environ.get("LAGO_DIR") or RAIZ / "dados" / "lago")


def caminho(*partes: str) -> str:
    return str(lago().joinpath(*partes))


def slot() -> str:
    return os.environ.get("CDC_SLOT", "sigma_cdc")


def publicacao() -> str:
    return os.environ.get("CDC_PUBLICACAO", "sigma_cdc")


def dsn() -> str:
    if os.environ.get("SIGMA_DSN"):
        return os.environ["SIGMA_DSN"]
    return psycopg.conninfo.make_conninfo(
        host=os.environ.get("HOST_DO_BANCO", "localhost"),
        port=os.environ.get("PORTA_DO_BANCO", "5432"),
        dbname=os.environ.get("NOME_DO_BANCO", "sigma"),
        user=os.environ.get("USUARIO_DO_BANCO", "sigma"),
        password=os.environ.get("SENHA_DO_BANCO", "sigma"),
    )


def conectar(**kwargs) -> psycopg.Connection:
    return psycopg.connect(dsn(), **kwargs)


# Parquet com ZSTD nível 3: o lago é lido por varredura de colunas (mês, almoxarifado,
# saldo, preço), e o ZSTD comprime ~2x melhor que o Snappy com descompressão rápida.
# Medição em docs/adr/0002-mecanismo-de-ingestao-e-formato-aberto.md.
def propriedades_escrita(compressao: str = "ZSTD") -> WriterProperties:
    if compressao.upper() == "ZSTD":
        return WriterProperties(compression="ZSTD", compression_level=3)
    return WriterProperties(compression=compressao.upper())
