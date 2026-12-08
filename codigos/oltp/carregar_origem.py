"""Carga da origem transacional (OLTP) a partir de raw.estoque.

A ingestão grava cada arquivo mensal do portal em raw.estoque (JSON bruto).
Este passo popula as tabelas da V1 que formam o sistema de origem do estoque:

    carga_execucao   uma linha por arquivo carregado (dataset + sha256)
    almoxarifado     cadastro, atualizado no lugar
    material         cadastro, atualizado no lugar
    estoque_saldo    foto do saldo por (material, almoxarifado, mês)
    carga_rejeitado  linhas recusadas, com o motivo

Regras (ADR 1 e ADR 0002):

- Idempotente: um arquivo já registrado em carga_execucao (mesmo sha256) não é
  lido de novo. Rodar duas vezes não muda nada.
- A descrição do material é limpa só do que é defeito de codificação (entidades
  HTML, mojibake, espaços, caixa). A normalização para análise (abreviações,
  unidades) continua na prata; a origem guarda o texto como o almoxarifado o
  registraria.
- Se o portal republicar um mês (arquivo com outro sha256 para o mesmo mês), a
  foto daquele mês é corrigida no lugar. A versão anterior não se perde: o CDC
  (ADR 0002) registra a mudança, com antes e depois, no lago em Delta.
- Linha com saldo ou preço ilegível, preço negativo, material ou almoxarifado
  vazio, ou chave repetida no mesmo arquivo vai para carga_rejeitado.

Uso: python -m codigos.oltp.carregar_origem
"""

from __future__ import annotations

import re
import sys
import unicodedata
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from psycopg.types.json import Jsonb

from codigos.banco_de_dados.conectar_com_banco_de_dados import conectar
from codigos.normalizar.limpeza import _corrigir_mojibake, _desfazer_html

DATASET = "estoque"
_ESPACOS = re.compile(r"\s+")
_NAO_NUMERICO = re.compile(r"[^0-9,.\-]")


def limpar_descricao(texto: str | None) -> str:
    """Tira defeitos de codificação e de digitação de espaço/caixa; não reescreve o texto."""
    texto = "" if texto is None else str(texto)
    texto = _corrigir_mojibake(_desfazer_html(texto))
    texto = unicodedata.normalize("NFC", texto)
    return _ESPACOS.sub(" ", texto).strip().upper()


def numero_brasileiro(texto: str | None) -> Decimal | None:
    """'R$ 1.234,56' -> Decimal('1234.56'); '120' -> Decimal('120'). None se ilegível."""
    if texto is None:
        return None
    bruto = _NAO_NUMERICO.sub("", str(texto))
    if not bruto or bruto in {"-", ",", "."}:
        return None
    if "," in bruto:
        bruto = bruto.replace(".", "").replace(",", ".")
    try:
        return Decimal(bruto)
    except InvalidOperation:
        return None


@dataclass(frozen=True)
class LinhaEstoque:
    material: str
    almoxarifado: str
    saldo: Decimal
    preco: Decimal | None
    valor_total: Decimal | None


def validar(registro: dict) -> tuple[LinhaEstoque | None, str | None]:
    """Devolve (linha, None) se a linha é válida, ou (None, motivo)."""
    if not isinstance(registro, dict):
        return None, "registro não é um objeto JSON"
    material = limpar_descricao(registro.get("material"))
    almoxarifado = limpar_descricao(registro.get("almoxarifado"))
    if not material:
        return None, "material vazio"
    if not almoxarifado:
        return None, "almoxarifado vazio"
    saldo = numero_brasileiro(registro.get("saldo"))
    if saldo is None:
        return None, "saldo ilegível"
    preco = numero_brasileiro(registro.get("preco"))
    if registro.get("preco") not in (None, "") and preco is None:
        return None, "preço ilegível"
    if preco is not None and preco < 0:
        return None, "preço negativo"
    valor_total = numero_brasileiro(registro.get("valor_total"))
    return LinhaEstoque(material, almoxarifado, saldo, preco, valor_total), None


def _id_cadastro(cur, tabela: str, coluna_id: str, coluna_nome: str, valor: str,
                 cache: dict[str, int]) -> int:
    if valor in cache:
        return cache[valor]
    # DO NOTHING + SELECT, e não DO UPDATE: um UPDATE sem mudança também viraria evento no CDC.
    cur.execute(
        f"INSERT INTO public.{tabela} ({coluna_nome}) VALUES (%s) "
        f"ON CONFLICT ({coluna_nome}) DO NOTHING RETURNING {coluna_id}",
        (valor,),
    )
    linha = cur.fetchone()
    if linha is None:
        cur.execute(f"SELECT {coluna_id} FROM public.{tabela} WHERE {coluna_nome} = %s", (valor,))
        linha = cur.fetchone()
    cache[valor] = linha[0]
    return cache[valor]


def carregar_arquivo(conn, hash_do_arquivo: str, mes: int, ano: int, dado: list) -> dict:
    """Carrega um arquivo mensal numa transação. Devolve as contagens."""
    data_referencia = date(ano, mes, 1)
    arquivo = f"estoque-do-almoxarifado-{mes:02d}-{ano}.json"
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO public.carga_execucao (dataset, arquivo, sha256, linhas_lidas)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (dataset, sha256) DO NOTHING
            RETURNING id_carga
            """,
            (DATASET, arquivo, hash_do_arquivo, len(dado)),
        )
        linha = cur.fetchone()
        if linha is None:  # outro processo carregou o mesmo arquivo
            return {"gravadas": 0, "rejeitadas": 0, "ignorado": True}
        id_carga = linha[0]

        almoxarifados: dict[str, int] = {}
        materiais: dict[str, int] = {}
        vistas: set[tuple[int, int]] = set()
        gravadas = rejeitadas = 0

        for registro in dado:
            valida, motivo = validar(registro)
            if valida is not None:
                id_almox = _id_cadastro(cur, "almoxarifado", "id_almoxarifado", "nome",
                                        valida.almoxarifado, almoxarifados)
                id_mat = _id_cadastro(cur, "material", "id_material", "descricao",
                                      valida.material, materiais)
                if (id_mat, id_almox) in vistas:
                    valida, motivo = None, "chave repetida no mesmo arquivo (material, almoxarifado)"
            if valida is None:
                cur.execute(
                    "INSERT INTO public.carga_rejeitado (id_carga, registro, motivo) VALUES (%s, %s, %s)",
                    (id_carga, Jsonb(registro), motivo),
                )
                rejeitadas += 1
                continue

            vistas.add((id_mat, id_almox))
            # Republicação do mês: corrige a foto no lugar só se algo mudou (o CDC guarda o antes).
            cur.execute(
                """
                INSERT INTO public.estoque_saldo
                    (id_material, id_almoxarifado, data_referencia, saldo,
                     preco_unitario, valor_total, id_carga)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id_material, id_almoxarifado, data_referencia) DO UPDATE
                   SET saldo = EXCLUDED.saldo,
                       preco_unitario = EXCLUDED.preco_unitario,
                       valor_total = EXCLUDED.valor_total,
                       id_carga = EXCLUDED.id_carga,
                       carregado_em = now()
                 WHERE (public.estoque_saldo.saldo, public.estoque_saldo.preco_unitario,
                        public.estoque_saldo.valor_total)
                       IS DISTINCT FROM (EXCLUDED.saldo, EXCLUDED.preco_unitario, EXCLUDED.valor_total)
                """,
                (id_mat, id_almox, data_referencia, valida.saldo, valida.preco,
                 valida.valor_total, id_carga),
            )
            gravadas += 1

        cur.execute(
            """
            UPDATE public.carga_execucao
               SET linhas_gravadas = %s, linhas_rejeitadas = %s, finalizado_em = now()
             WHERE id_carga = %s
            """,
            (gravadas, rejeitadas, id_carga),
        )
    return {"gravadas": gravadas, "rejeitadas": rejeitadas, "ignorado": False}


def carregar_origem(conn) -> dict:
    """Carrega, em ordem cronológica, os arquivos de raw.estoque ainda não carregados."""
    pendentes = conn.execute(
        """
        SELECT e.hash_do_arquivo, e.mes_de_referencia, e.ano_de_referencia, e.dado_bruto
          FROM raw.estoque AS e
         WHERE NOT EXISTS (
               SELECT 1 FROM public.carga_execucao AS c
                WHERE c.dataset = %s AND c.sha256 = e.hash_do_arquivo)
         ORDER BY e.ano_de_referencia, e.mes_de_referencia, e.hash_do_arquivo
        """,
        (DATASET,),
    ).fetchall()
    total = {"arquivos": 0, "gravadas": 0, "rejeitadas": 0}
    for hash_do_arquivo, mes, ano, dado in pendentes:
        resultado = carregar_arquivo(conn, hash_do_arquivo, mes, ano, dado or [])
        if resultado["ignorado"]:
            continue
        total["arquivos"] += 1
        total["gravadas"] += resultado["gravadas"]
        total["rejeitadas"] += resultado["rejeitadas"]
        print(f"{mes:02d}/{ano}: {resultado['gravadas']} linhas gravadas, "
              f"{resultado['rejeitadas']} rejeitadas")
    return total


def main() -> int:
    with conectar() as conn:
        total = carregar_origem(conn)
        contagem = conn.execute(
            """
            SELECT (SELECT count(*) FROM public.material),
                   (SELECT count(*) FROM public.almoxarifado),
                   (SELECT count(*) FROM public.estoque_saldo),
                   (SELECT count(DISTINCT data_referencia) FROM public.estoque_saldo)
            """
        ).fetchone()
    print(
        f"Origem OLTP: {total['arquivos']} arquivo(s) novo(s), {total['gravadas']} linhas gravadas, "
        f"{total['rejeitadas']} rejeitadas. Estado: {contagem[0]} materiais, "
        f"{contagem[1]} almoxarifados, {contagem[2]} saldos em {contagem[3]} meses."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
