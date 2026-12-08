"""Camada aberta do SIGMA-UnB: lote e CDC da origem OLTP para Delta Lake.

    python -m aberto lote [--completo] [--meses AAAA-MM,...]
    python -m aberto cdc [--continuo SEG] [--sem-avancar] [--remover]
    python -m aberto demonstrar [--manter]
    python -m aberto ler          # lê o lago com pyarrow puro, sem a biblioteca do Delta
    python -m aberto conferir     # compara o espelho do CDC com a origem, linha a linha
    python -m aberto medir        # CSV x Parquet Snappy x Parquet ZSTD (medição do ADR 0002)
    python -m aberto manutencao   # compacta arquivos pequenos e aplica a retenção (VACUUM)
"""

from __future__ import annotations

import argparse
import sys

from . import cdc, config, demonstracao, lote

RETENCAO_HORAS = 7 * 24


def ler() -> None:
    """Prova de que o dado não fica refém do motor: lê os Parquet só com pyarrow."""
    import pyarrow.parquet as pq

    for nome in ("origem/estoque_saldo", "origem/material", "origem/almoxarifado",
                 "cdc/mudancas", "espelho/estoque_saldo", "espelho/material", "espelho/almoxarifado"):
        tabela = lote.abrir(config.caminho(*nome.split("/")))
        if tabela is None:
            print(f"{nome:<24} (ainda não existe)")
            continue
        # O log do Delta diz quais arquivos estão ativos; o conteúdo é Parquet comum.
        arquivos = [u.removeprefix("file://") for u in tabela.file_uris()]
        linhas = sum(pq.ParquetFile(a).metadata.num_rows for a in arquivos)
        codecs = {pq.ParquetFile(a).metadata.row_group(0).column(0).compression for a in arquivos
                  if pq.ParquetFile(a).metadata.num_row_groups}
        particoes = tabela.metadata().partition_columns
        print(f"{nome:<24} versão {tabela.version():>3}  {len(arquivos):>3} arquivo(s)  "
              f"{linhas:>7} linhas  compressão {','.join(sorted(codecs)) or '-'}  "
              f"partição {','.join(particoes) or '-'}")


def medir() -> None:
    """ADR 0002: tamanho e tempo de leitura do estoque_saldo em CSV, Parquet Snappy e Parquet ZSTD."""
    import shutil
    import tempfile
    import time
    from pathlib import Path

    import pyarrow.csv as pcsv
    import pyarrow.dataset as ds
    from deltalake import DeltaTable, write_deltalake

    tabela = lote.abrir(config.caminho("origem", "estoque_saldo"))
    if tabela is None:
        raise SystemExit("rode `python -m aberto lote` antes")
    dados = tabela.to_pyarrow_dataset().to_table()
    ano_recente = max(dados.column("ano").to_pylist())

    def tamanho(caminho: Path) -> int:
        return sum(a.stat().st_size for a in caminho.rglob("*") if a.is_file() and "_delta_log" not in a.parts)

    temp = Path(tempfile.mkdtemp())
    try:
        csv = temp / "estoque.csv"
        pcsv.write_csv(dados, csv)
        inicio = time.perf_counter()
        pcsv.read_csv(csv)
        tempo_csv = time.perf_counter() - inicio
        print(f"{dados.num_rows} linhas, {len(set(dados.column('mes').to_pylist()))} meses")
        print(f"{'formato':<16}{'tamanho':>12}{'ler um ano':>14}")
        print(f"{'CSV':<16}{tamanho(temp) / 1024:>10.0f} kB{tempo_csv * 1000:>12.1f} ms (lê tudo)")
        for codec in ("SNAPPY", "ZSTD"):
            destino = temp / codec
            write_deltalake(str(destino), dados, partition_by=["ano"],
                            writer_properties=config.propriedades_escrita(codec))
            inicio = time.perf_counter()
            for _ in range(20):
                (DeltaTable(str(destino)).to_pyarrow_dataset()
                 .to_table(filter=ds.field("ano") == ano_recente))
            tempo = (time.perf_counter() - inicio) / 20
            print(f"{'Parquet ' + codec:<16}{tamanho(destino) / 1024:>10.0f} kB{tempo * 1000:>12.1f} ms")
    finally:
        shutil.rmtree(temp)


def manutencao() -> None:
    for nome in ("origem/estoque_saldo", "cdc/mudancas", "espelho/estoque_saldo",
                 "espelho/material", "espelho/almoxarifado"):
        tabela = lote.abrir(config.caminho(*nome.split("/")))
        if tabela is None:
            continue
        compactado = tabela.optimize.compact(writer_properties=config.propriedades_escrita())
        apagados = tabela.vacuum(retention_hours=RETENCAO_HORAS, dry_run=False)
        print(f"{nome}: {compactado.get('numFilesRemoved', 0)} arquivo(s) compactado(s), "
              f"{len(apagados)} arquivo(s) com mais de {RETENCAO_HORAS} h apagado(s) pelo VACUUM")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m aberto", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="comando", required=True)

    p_lote = sub.add_parser("lote", help="origem OLTP -> dados/lago/origem (Delta)")
    p_lote.add_argument("--completo", action="store_true", help="reescreve todos os meses")
    p_lote.add_argument("--meses", default="", help="força estes meses (AAAA-MM separados por vírgula)")

    p_cdc = sub.add_parser("cdc", help="mudanças da origem -> dados/lago/cdc e espelho")
    p_cdc.add_argument("--continuo", type=int, metavar="SEG", help="fica lendo a cada SEG segundos")
    p_cdc.add_argument("--limite", type=int, default=5000, help="mudanças por leitura")
    p_cdc.add_argument("--sem-avancar", action="store_true", help="não avança o slot (simula queda)")
    p_cdc.add_argument("--remover", action="store_true", help="apaga o slot de replicação")

    p_demo = sub.add_parser("demonstrar", help="altera a origem e mostra o efeito no lago")
    p_demo.add_argument("--manter", action="store_true", help="não desfaz as mudanças no fim")

    sub.add_parser("ler", help="lê o lago só com pyarrow e mostra arquivos, linhas e compressão")
    sub.add_parser("conferir", help="compara o espelho do CDC com a origem (sai com 1 se diferente)")
    sub.add_parser("medir", help="compara CSV, Parquet Snappy e ZSTD (ADR 0002)")
    sub.add_parser("manutencao", help="compacta e aplica a retenção de 7 dias (VACUUM)")

    args = parser.parse_args(argv)
    if args.comando == "lote":
        lote.executar(completo=args.completo,
                      meses_forcados=[m.strip() for m in args.meses.split(",") if m.strip()])
    elif args.comando == "cdc":
        if args.remover:
            cdc.remover()
        else:
            cdc.executar(continuo=args.continuo, limite=args.limite, avancar=not args.sem_avancar)
    elif args.comando == "demonstrar":
        demonstracao.executar(manter=args.manter)
    elif args.comando == "ler":
        ler()
    elif args.comando == "conferir":
        return 0 if cdc.conferir() else 1
    elif args.comando == "medir":
        medir()
    elif args.comando == "manutencao":
        manutencao()
    return 0


if __name__ == "__main__":
    sys.exit(main())
