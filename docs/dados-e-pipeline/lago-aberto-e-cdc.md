# Origem OLTP, lago aberto e CDC

Como o dado sai da origem transacional e chega a um armazenamento em formato aberto, por dois caminhos de natureza diferente. A decisão e as medições estão no [ADR 0002](adr/0002-mecanismo-de-ingestao-e-formato-aberto.md).

```
raw.estoque ──origem──▶ public.material / almoxarifado / estoque_saldo   (OLTP, V1)
                              │                     │
                        lote_aberto            WAL (wal_level=logical)
                   (REPEATABLE READ,                │ slot sigma_cdc, pgoutput
                    só meses mudados)               ▼
                              ▼                    cdc
              dados/lago/origem/*        dados/lago/cdc/mudancas   (changelog)
              (Delta, Parquet ZSTD,      dados/lago/espelho/*      (estado atual, MERGE)
               partição por ano)
```

## Os três serviços

| Serviço | O que faz | Comando |
|---|---|---|
| `origem` | Popula a origem OLTP a partir de `raw.estoque`: um arquivo por transação; arquivo já carregado (mesmo sha256) é pulado; linha inválida vai para `carga_rejeitado` | `python -m codigos.oltp.carregar_origem` |
| `lote_aberto` | Copia a origem para `dados/lago/origem/` em Delta Lake. Regrava só os meses cuja impressão digital (linhas + md5) mudou | `python -m aberto lote` |
| `cdc` | Lê do WAL as mudanças confirmadas nas tabelas da publicação `sigma_cdc` (V14) e grava o changelog e o espelho | `python -m aberto cdc` |

Os três sobem com `docker compose up --build`, depois do `ingest`. O Dagster roda os três no `pipeline_mensal` e o `cdc` também de hora em hora (`capturar_mudancas_job`).

## Tabelas do lago

| Caminho em `dados/lago/` | Conteúdo | Partição |
|---|---|---|
| `origem/estoque_saldo` | foto do saldo: uma linha por material, almoxarifado e mês, mais `ano`, `mes` e `extraido_em` | `ano` |
| `origem/material`, `origem/almoxarifado` | cadastros inteiros | — |
| `controle/lote_meses` | impressão digital de cada mês já gravado (linhas e md5) | — |
| `cdc/mudancas` | uma linha por mudança: `tabela`, `operacao`, `lsn_commit`, `ordem`, `xid`, `commit_em`, `chave`, `antes` e `depois` (JSON) | `tabela` |
| `espelho/material`, `espelho/almoxarifado`, `espelho/estoque_saldo` | estado atual de cada tabela da origem, mantido por `MERGE` | — |

Todas são Delta Lake sobre Parquet com compressão ZSTD. Qualquer leitor de Delta (Spark, DuckDB, Trino, Polars) lê o lago. `python -m aberto ler` lê os arquivos só com o pyarrow, sem a biblioteca do Delta, para mostrar que o dado não depende do motor.

## Semântica de entrega

- **Lote:** idempotente por mês. Um mês é sempre substituído inteiro, numa única transação Delta (`overwrite` com `predicate`). Rodar de novo sem mudança na origem não grava nada.
- **CDC:** pelo menos uma vez na leitura e efetivamente uma vez no lago. As mudanças são lidas sem consumir (`pg_logical_slot_peek_binary_changes`), gravadas com `MERGE` pela chave `(tabela, lsn_commit, ordem)`, e só depois o slot avança. Uma queda no meio faz as mesmas transações voltarem, e o `MERGE` descarta as repetidas.
- **Dado atrasado:** um mês publicado com atraso é um mês novo para o lote (impressão inexistente) e é gravado. Um mês republicado tem outra impressão e é regravado. Não há janela fixa. Para forçar: `python -m aberto lote --meses 2022-08` ou `--completo`.

## Demonstração

```bash
make demo-cdc            # ou: docker compose run --build --rm --no-deps cdc demonstrar
```

A demonstração faz, em ordem:

1. Renomeia um material e soma 10 ao saldo dele, numa transação. Cria e depois apaga um almoxarifado, em outras duas.
2. Roda o CDC sem avançar o slot, simulando uma queda. Roda de novo: as 4 mudanças voltam e 0 são gravadas outra vez.
3. Mostra o changelog com o antes e o depois, e o espelho atualizado.
4. Roda o lote duas vezes: a primeira regrava só o mês alterado e a segunda não grava nada.
5. Desfaz as mudanças na origem.

O `make demo-cdc` termina com `conferir`, que compara o espelho com a origem linha a linha. Trecho da saída com a amostra de `testes/dados/amostra`:

```
=== 5. CDC de novo: as mesmas transações voltam e não duplicam ===
4 mudança(s) lida(s) até 0/1B09638; 0 nova(s) no changelog (repetidas descartadas: 4).

=== 6. Changelog dessas transações (dados/lago/cdc/mudancas) ===
  0/1B09278 #0 UPDATE material      chave={"id_material": "1"} antes={'descricao': 'PAPEL A4, ...'} depois={'descricao': 'PAPEL A4, ... [DEMO CDC]'}
  0/1B09278 #1 UPDATE estoque_saldo chave={... "id_material": "1"} antes={'saldo': '120.000'} depois={'saldo': '130.000'}
  0/1B09578 #0 INSERT almoxarifado  chave={"id_almoxarifado": "5"} antes=- depois={'nome': 'DEMO CDC'}
  0/1B09608 #0 DELETE almoxarifado  chave={"id_almoxarifado": "5"} antes={'nome': 'DEMO CDC'} depois=-

=== 7. Lote: regrava só o mês alterado; a 2ª execução não grava nada ===
Lote em /app/dados/lago (origem no LSN 0/1B09638): 1 mês(es) gravado(s) (20 linhas), ...
Lote em /app/dados/lago (origem no LSN 0/1B09638): 0 mês(es) gravado(s) (0 linhas), ...
```

## Operação

| Situação | O que fazer |
|---|---|
| Ver o que há no lago | `make lago` (atualiza e lista) ou `docker compose run --rm cdc ler` |
| Acompanhar mudanças ao vivo | `docker compose run --rm cdc cdc --continuo 10` |
| Conferir espelho × origem | `docker compose run --rm cdc conferir` (sai com 1 se houver diferença) |
| Compactar e apagar versões com mais de 7 dias | `docker compose run --rm cdc manutencao` |
| O CDC ficou parado e o slot foi invalidado (WAL retido passou de `CDC_WAL_MAXIMO`, padrão 1 GB) | `docker compose run --rm cdc cdc --remover`; a próxima execução recria o slot e refaz a foto do espelho |
| Medir formatos (CSV × Snappy × ZSTD) com a carga real | `docker compose run --rm cdc medir` |

O slot retém WAL enquanto o CDC não lê. Cada execução imprime o WAL retido (`slot em 0/..., WAL retido ...`). O gatilho do ADR 0002 é passar de 512 MB.

## Testes

`testes/teste_cdc_e_lote_aberto.py`:

- decodificação do protocolo `pgoutput`, com bytes montados à mão (Relation, Insert, Update com TOAST não alterado, Delete, Begin e Commit);
- limpeza da origem (preço brasileiro, entidades HTML, motivos de rejeição);
- ponta a ponta com banco real: carga da origem idempotente, lote que não regrava, CDC com queda simulada sem duplicar, espelho igual à origem.

O `make testes` sobe o PostgreSQL de teste com `wal_level=logical`.
