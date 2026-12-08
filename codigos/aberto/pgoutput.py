"""Decodificador das mensagens do plugin pgoutput (protocolo de replicação lógica, versão 1).

O PostgreSQL entrega as mudanças de cada transação confirmada como uma sequência de
mensagens binárias: Begin, Relation (o esquema da tabela), Insert/Update/Delete/Truncate
e Commit. Este módulo transforma essas mensagens em dicionários Python.

Referência: https://www.postgresql.org/docs/16/protocol-logicalrep-message-formats.html

Lemos as mensagens pela interface SQL (pg_logical_slot_peek_binary_changes), que não
exige conexão de replicação: o psycopg 3 do projeto basta.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

# Época do PostgreSQL: microssegundos desde 2000-01-01 UTC
_EPOCA_PG = datetime(2000, 1, 1, tzinfo=timezone.utc)


def lsn_texto(valor: int) -> str:
    """64 bits -> 'XXXXXXXX/XXXXXXXX', o formato pg_lsn."""
    return f"{valor >> 32:X}/{valor & 0xFFFFFFFF:X}"


def lsn_numero(texto: str) -> int:
    alto, baixo = texto.split("/")
    return (int(alto, 16) << 32) | int(baixo, 16)


def _tempo_pg(micros: int) -> datetime:
    return _EPOCA_PG + timedelta(microseconds=micros)


@dataclass
class Coluna:
    nome: str
    tipo_oid: int
    typmod: int
    chave: bool


@dataclass
class Relacao:
    oid: int
    esquema: str
    tabela: str
    identidade: str  # d = default (PK), f = full, i = índice, n = nothing
    colunas: list[Coluna] = field(default_factory=list)

    @property
    def nome(self) -> str:
        return f"{self.esquema}.{self.tabela}"


class _Leitor:
    def __init__(self, dados: bytes) -> None:
        self.dados = memoryview(dados)
        self.pos = 0

    def byte(self) -> str:
        valor = chr(self.dados[self.pos])
        self.pos += 1
        return valor

    def _desempacotar(self, formato: str, tamanho: int):
        valor = struct.unpack_from(formato, self.dados, self.pos)[0]
        self.pos += tamanho
        return valor

    def int8(self) -> int:
        return self._desempacotar("!b", 1)

    def int16(self) -> int:
        return self._desempacotar("!h", 2)

    def int32(self) -> int:
        return self._desempacotar("!i", 4)

    def uint32(self) -> int:
        return self._desempacotar("!I", 4)

    def int64(self) -> int:
        return self._desempacotar("!q", 8)

    def uint64(self) -> int:
        return self._desempacotar("!Q", 8)

    def texto(self) -> str:
        fim = bytes(self.dados[self.pos:]).index(b"\x00")
        valor = bytes(self.dados[self.pos:self.pos + fim]).decode("utf-8")
        self.pos += fim + 1
        return valor

    def bytes_(self, n: int) -> bytes:
        valor = bytes(self.dados[self.pos:self.pos + n])
        self.pos += n
        return valor


# Marcador de valor TOAST não alterado: o servidor não reenvia o valor grande.
NAO_ALTERADO = object()


def _tupla(leitor: _Leitor, relacao: Relacao) -> dict[str, object]:
    n = leitor.int16()
    valores: dict[str, object] = {}
    for i in range(n):
        tipo = leitor.byte()
        nome = relacao.colunas[i].nome if i < len(relacao.colunas) else f"coluna_{i}"
        if tipo == "n":
            valores[nome] = None
        elif tipo == "u":
            valores[nome] = NAO_ALTERADO
        elif tipo == "t":
            valores[nome] = leitor.bytes_(leitor.int32()).decode("utf-8")
        elif tipo == "b":
            valores[nome] = leitor.bytes_(leitor.int32())
        else:
            raise ValueError(f"tipo de dado desconhecido na tupla: {tipo!r}")
    return valores


class Decodificador:
    """Guarda o esquema das tabelas (mensagens Relation) entre as mensagens."""

    def __init__(self) -> None:
        self.relacoes: dict[int, Relacao] = {}

    def decodificar(self, dados: bytes) -> dict:
        leitor = _Leitor(dados)
        tipo = leitor.byte()

        if tipo == "B":
            return {"tipo": "begin", "lsn_final": leitor.uint64(),
                    "commit_em": _tempo_pg(leitor.int64()), "xid": leitor.uint32()}
        if tipo == "C":
            leitor.int8()  # flags (sem uso)
            return {"tipo": "commit", "lsn_commit": leitor.uint64(), "lsn_fim": leitor.uint64(),
                    "commit_em": _tempo_pg(leitor.int64())}
        if tipo == "R":
            oid = leitor.uint32()
            esquema, tabela = leitor.texto(), leitor.texto()
            relacao = Relacao(oid, esquema, tabela, leitor.byte())
            for _ in range(leitor.int16()):
                flags = leitor.int8()
                relacao.colunas.append(
                    Coluna(leitor.texto(), leitor.uint32(), leitor.int32(), bool(flags & 1)))
            self.relacoes[oid] = relacao
            return {"tipo": "relation", "relacao": relacao}
        if tipo == "I":
            relacao = self.relacoes[leitor.uint32()]
            if leitor.byte() != "N":
                raise ValueError("Insert sem tupla nova")
            return {"tipo": "insert", "relacao": relacao, "antes": None,
                    "depois": _tupla(leitor, relacao)}
        if tipo == "U":
            relacao = self.relacoes[leitor.uint32()]
            marca, antes = leitor.byte(), None
            if marca in ("K", "O"):
                antes = _tupla(leitor, relacao)
                marca = leitor.byte()
            if marca != "N":
                raise ValueError("Update sem tupla nova")
            depois = _tupla(leitor, relacao)
            # TOAST não alterado: o valor é o mesmo de antes (com REPLICA IDENTITY FULL o antes vem completo)
            if antes:
                depois = {k: (antes.get(k) if v is NAO_ALTERADO else v) for k, v in depois.items()}
            return {"tipo": "update", "relacao": relacao, "antes": antes, "depois": depois}
        if tipo == "D":
            relacao = self.relacoes[leitor.uint32()]
            leitor.byte()  # K (só a chave) ou O (linha inteira)
            return {"tipo": "delete", "relacao": relacao, "antes": _tupla(leitor, relacao),
                    "depois": None}
        if tipo == "T":
            n = leitor.int32()
            leitor.int8()  # opções (CASCADE / RESTART IDENTITY)
            oids = [leitor.uint32() for _ in range(n)]
            return {"tipo": "truncate", "relacoes": [self.relacoes[o] for o in oids if o in self.relacoes]}
        # Origin (O), Type (Y), Message (M): sem efeito nos dados das tabelas publicadas
        return {"tipo": "ignorado", "codigo": tipo}
