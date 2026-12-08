"""Tipos do PostgreSQL -> tipos do Arrow/Delta, e conversão do texto do pgoutput."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

import pyarrow as pa

BOOL, INT8, INT2, INT4, TEXT = 16, 20, 21, 23, 25
FLOAT4, FLOAT8, BPCHAR, VARCHAR = 700, 701, 1042, 1043
DATE, TIMESTAMP, TIMESTAMPTZ, NUMERIC = 1082, 1114, 1184, 1700


def _precisao_escala(typmod: int) -> tuple[int, int] | None:
    if typmod < 4:
        return None  # numeric sem precisão declarada
    valor = typmod - 4
    return (valor >> 16) & 0xFFFF, valor & 0xFFFF


def tipo_arrow(tipo_oid: int, typmod: int) -> pa.DataType:
    if tipo_oid == BOOL:
        return pa.bool_()
    if tipo_oid in (INT2, INT4, INT8):
        return pa.int64()
    if tipo_oid in (FLOAT4, FLOAT8):
        return pa.float64()
    if tipo_oid == NUMERIC:
        ps = _precisao_escala(typmod)
        return pa.decimal128(*ps) if ps else pa.string()
    if tipo_oid == DATE:
        return pa.date32()
    if tipo_oid == TIMESTAMP:
        return pa.timestamp("us")
    if tipo_oid == TIMESTAMPTZ:
        return pa.timestamp("us", tz="UTC")
    return pa.string()  # text, varchar, char, json, uuid...


def converter(texto: str | None, tipo: pa.DataType):
    """Valor em texto (formato de saída do PostgreSQL) -> valor Python do tipo Arrow."""
    if texto is None:
        return None
    if pa.types.is_boolean(tipo):
        return texto == "t"
    if pa.types.is_integer(tipo):
        return int(texto)
    if pa.types.is_floating(tipo):
        return float(texto)
    if pa.types.is_decimal(tipo):
        return Decimal(texto)
    if pa.types.is_date(tipo):
        return date.fromisoformat(texto)
    if pa.types.is_timestamp(tipo):
        momento = datetime.fromisoformat(texto)
        if tipo.tz:
            return momento.astimezone(timezone.utc)
        return momento
    return texto


def esquema_arrow(colunas) -> pa.Schema:
    """colunas: iterável de (nome, tipo_oid, typmod)."""
    return pa.schema([pa.field(nome, tipo_arrow(oid, mod)) for nome, oid, mod in colunas])
