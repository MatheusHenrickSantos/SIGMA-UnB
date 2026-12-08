# ADR 0002 — Ingestão em lote e CDC da origem para um lago em Delta Lake

| Campo | Valor |
|---|---|
| Status | Aceito (08/12/2026) |
| Data | 08/12/2026 |
| Entrega | E2 (implementada na `main` depois do prazo; ver *Histórico*) |
| Autores | Rascunho e implementação com assistente de IA (Claude), a pedido da Squad; aceito pela Squad em 08/12/2026 |
| ADRs relacionados | [ADR 1](adr/adr-1.md), [0007](adr/0007-modelo-estrela-para-comparacao-de-precos.md), [0009](adr/0009-ingestao-direta-na-raw.md) |

## Histórico

A decisão original da E2 (Delta Lake com Parquet ZSTD e um CDC) foi escrita na branch `e2-entrega`, que nunca entrou na `main` e não existe mais no remoto. Até 08/12/2026 este arquivo era o modelo em branco, e a `main` não tinha nem CDC nem formato aberto: a revisão dos gatilhos de 24/11 registrou a lacuna. Este ADR registra a decisão como ela está implementada hoje na `main`.

## Contexto

O enunciado exige que o dado saia da origem OLTP e chegue a um armazenamento analítico em formato aberto **por dois caminhos de natureza diferente**: um lote e um fluxo de mudanças (CDC ou streaming).

Até aqui, a ingestão gravava as respostas das APIs direto na `raw` do PostgreSQL (ADR 0009). O dbt transformava raw → bronze → prata → ouro no próprio PostgreSQL (ADR 0007). As tabelas OLTP da V1 (`material`, `almoxarifado`, `estoque_saldo`) existiam, mas nada gravava nelas. Faltavam três coisas:

1. uma origem transacional populada, que muda de estado;
2. um lago em formato aberto, que qualquer leitor compatível consiga ler sem o PostgreSQL;
3. uma captura das mudanças da origem que não fosse uma releitura completa.

Forças em jogo:

- **Volume pequeno.** São cerca de 1.000 linhas de estoque por mês, 39 meses publicados (39.191 linhas) e 2.306 materiais. Um motor distribuído não se justifica.
- **A origem muda pouco e em lote.** O portal publica um arquivo por mês. Mesmo assim há mudança de estado: um mês republicado corrige saldos, um material é renomeado e o portal publica meses atrasados (29% dos meses estão faltando; ver [confiabilidade](dados-e-pipeline/confiabilidade.md)).
- **Tudo precisa subir com `docker compose up`** em máquina comum, sem nuvem paga.
- **A Squad conhece Python, PostgreSQL e dbt.** Não conhece Kafka nem Spark.

## Alternativas consideradas

### A. Opção nula: ficar só no PostgreSQL, com `INSERT ... SELECT` agendado

O dbt já materializa a ouro no PostgreSQL, e um `INSERT ... SELECT` agendado copiaria a origem para tabelas analíticas.

- **Prós:** nenhuma peça nova; o que já roda continua rodando.
- **Contras:** não atende o requisito de formato aberto, porque o dado fica preso ao PostgreSQL. Um `INSERT ... SELECT` periódico também não é CDC: não vê o estado intermediário, não guarda o *antes* de uma mudança e não distingue uma linha apagada de uma que nunca existiu.

### B. Delta Lake (delta-rs) + lote por mês + CDC por decodificação lógica nativa (escolhida)

- **Lote:** a origem é lida numa transação `REPEATABLE READ` e gravada em Delta sobre Parquet ZSTD, particionado por ano. Só são regravados os meses cuja impressão digital (número de linhas e md5 do conteúdo) mudou.
- **CDC:** um slot de replicação lógica com o plugin `pgoutput`, que já vem no PostgreSQL. As mudanças são lidas pela interface SQL (`pg_logical_slot_peek_binary_changes`), decodificadas em Python e gravadas num changelog Delta e num espelho mantido por `MERGE`.
- **Prós:** nenhum serviço novo no ar; a biblioteca `deltalake` é um pip install, sem JVM. O lago é Parquet comum com um log de transações, que Spark, DuckDB, Trino e o pyarrow puro conseguem ler. O CDC lê do WAL e captura todo INSERT, UPDATE, DELETE e TRUNCATE confirmado, com o antes e o depois.
- **Contras:** o decodificador do protocolo `pgoutput` é código próprio (cerca de 150 linhas, com testes). O CDC roda por consulta periódica (*polling*), não por fluxo contínuo. E um slot parado retém WAL no servidor.

### C. Apache Iceberg (pyiceberg)

- **Prós:** formato aberto equivalente, com evolução de partição mais flexível.
- **Contras:** exige um catálogo (REST, SQL ou Hive) como serviço ou banco à parte, e o espelho do CDC dependeria do suporte a *upsert* do pyiceberg, mais recente e menos usado que o `MERGE` do delta-rs. Nenhum ganho no nosso volume.

### D. Debezium + Kafka (ou Redpanda) + conector de destino

- **Prós:** é o padrão de mercado para CDC; streaming de verdade, com o offset guardado no Kafka.
- **Contras:** três ou quatro serviços JVM a mais no compose (da ordem de 1 a 2 GB de RAM), mais um conector Delta ou Iceberg que não existe pronto sem Spark ou Kafka Connect pago. O custo de operação é desproporcional para cerca de 1.000 mudanças por mês, e a Squad não conhece a ferramenta.

### E. Gatilhos (*triggers*) de auditoria na origem

- **Prós:** simples e em SQL puro.
- **Contras:** escreve uma tabela a mais a cada mudança, dentro da transação da origem, o que pesa na escrita do sistema transacional. Não pega `TRUNCATE` sem gatilho próprio. E continua sendo preciso levar a tabela de auditoria ao lago por outro processo.

## Medição

Medido em 08/12/2026 numa máquina de desenvolvimento (PostgreSQL 16, Python 3.13, deltalake 1.7.0). A carga real não estava disponível nesse ambiente. Por isso, a comparação de formatos usa um **volume sintético na escala da carga real**: 2.300 materiais, 2 almoxarifados, 39 meses e 81.075 linhas, que é o dobro do estoque real para pesar mais. Para refazer com a carga real: `docker compose run --rm cdc medir`.

**Formato** (`python -m aberto medir`; o tempo de leitura é a média de 20 leituras de um ano, filtrado pela partição):

| Formato | Tamanho | Ler um ano |
|---|---:|---:|
| CSV | 9.269 kB | 21,5 ms (lê o arquivo inteiro) |
| Parquet Snappy (Delta) | 185 kB | 7,3 ms |
| **Parquet ZSTD nível 3 (Delta)** | **139 kB** | **7,6 ms** |

O ZSTD ocupa 25% menos que o Snappy, com o mesmo tempo de leitura dentro do ruído. Ler um ano lê só a partição daquele ano.

**Lote** (amostra de `testes/dados/amostra` e volume sintético):

- 1ª execução: 39 meses gravados (81.075 linhas). A 2ª execução sem mudança na origem não grava nada.
- Um mês atrasado (10/2025, carregado depois de 11 e 12/2025): só ele foi gravado.
- Um saldo alterado em 12/2025: só 12/2025 foi regravado.

**CDC** (`python -m aberto cdc`, tempo total do processo, incluindo subir o Python):

| Mudanças na origem | Tempo até o lago |
|---|---:|
| 2.084 UPDATE (um mês do volume sintético) | 0,65 s |
| 25.108 UPDATE (uma transação, 12 meses) | 1,5 s |

- Depois dessas mudanças, `python -m aberto conferir` comparou o espelho com a origem linha a linha nas três tabelas: tudo igual (81.075 linhas no estoque).
- **Idempotência:** com o processo simulando uma queda depois de gravar e antes de avançar o slot (`--sem-avancar`), a releitura trouxe as 4 mudanças de novo, e 0 delas foram gravadas, porque o `MERGE` descartou as 4 repetidas. Coberto por `testes/teste_cdc_e_lote_aberto.py`.

## Decisão

Adotamos a **alternativa B**.

**Origem OLTP.** O serviço `origem` (`codigos/oltp/carregar_origem.py`) popula `material`, `almoxarifado`, `estoque_saldo`, `carga_execucao` e `carga_rejeitado` a partir de `raw.estoque`:

- cada arquivo é carregado numa transação;
- um arquivo já carregado (mesmo sha256) é pulado;
- uma linha inválida vai para `carga_rejeitado` com o motivo;
- um mês republicado corrige a foto no lugar, e o CDC guarda o antes.

**Lago.** Delta Lake em `dados/lago/`, Parquet com ZSTD nível 3:

| Tabela | Caminho | Partição | Escrita |
|---|---|---|---|
| Estoque (lote) | `origem/estoque_saldo` | `ano` | `overwrite` com `predicate` nos meses mudados |
| Cadastros (lote) | `origem/material`, `origem/almoxarifado` | — | reescrita só se mudou |
| Changelog (CDC) | `cdc/mudancas` | `tabela` | `MERGE` insere se `(tabela, lsn_commit, ordem)` não existe |
| Espelho (CDC) | `espelho/<tabela>` | — | `MERGE` por chave primária (upsert ou delete) |

A partição por ano dá cerca de 8 a 12 mil linhas por partição no volume real (39.191 linhas de 2021 a 2025). O acesso típico é por período (mês ou ano). Particionar por mês daria 39 arquivos de cerca de mil linhas cada, e o Delta pagaria mais em metadados e em arquivos pequenos do que ganharia em poda.

**Semântica de entrega:**

- **Lote:** idempotente por mês. Um mês é sempre substituído inteiro numa transação Delta, e reprocessar sem mudança não grava nada.
- **CDC:** pelo menos uma vez na leitura e efetivamente uma vez no lago. O slot só avança (`pg_replication_slot_advance`) depois que o changelog e o espelho foram gravados. Se o processo cair no meio, as mesmas transações voltam, e o `MERGE` pela chave descarta a repetição. A posição de leitura fica no servidor (`confirmed_flush_lsn`), não num arquivo local que pode se perder.

**Dado atrasado e reprocessamento de janela.** Não há janela fixa. O lote compara a impressão digital de cada mês da origem com a gravada em `controle/lote_meses`:

- um mês que chega atrasado (por exemplo, 08/2022 publicado em 2026) é um mês novo e é gravado;
- um mês republicado tem outra impressão e é regravado;
- um mês que sumiu da origem é apagado do lago;
- para forçar: `--meses 2022-08` ou `--completo`.

No CDC, o atraso não existe como conceito: a ordem é a do commit no WAL.

**Agenda.** O lote roda no `pipeline_mensal` do Dagster (dia 20). O CDC roda nele e também num job próprio de hora em hora (`capturar_mudancas_job`), com retry de 3 tentativas.

## Consequências

- **Positivas:**
  - o requisito de CDC e de formato aberto passa a estar na `main`, com uma demonstração reproduzível (`make demo-cdc`);
  - o dado não fica preso ao PostgreSQL: `python -m aberto ler` lê o lago só com o pyarrow;
  - o changelog guarda a história das entidades que mudam de estado (renomeação de material, saldo corrigido numa republicação), que a origem não guarda.
- **Negativas e custos:**
  - um slot parado retém WAL. O limite `max_slot_wal_keep_size=1GB` invalida o slot em vez de encher o disco; aí é preciso `cdc --remover`, e a próxima execução refaz a foto do espelho;
  - o decodificador do protocolo é nosso: uma mudança de versão do protocolo do PostgreSQL exigiria ajustá-lo (fixamos `proto_version 1`, estável desde o PostgreSQL 10);
  - a análise (dbt, ouro, painel) continua no PostgreSQL (ADR 0007). O lago é o armazenamento aberto e a trilha de mudanças; ele não substitui a ouro.
- **O que mudou no repositório:**
  - serviços `origem`, `lote_aberto` e `cdc` no `docker-compose.yml`, e `wal_level=logical` no `db`;
  - a migração V14 (publicação `sigma_cdc` e `REPLICA IDENTITY FULL`);
  - os pacotes `codigos/oltp/` e `codigos/aberto/`;
  - os comandos `make lago`, `make cdc` e `make demo-cdc`;
  - os ops e o job no Dagster;
  - testes em `testes/teste_cdc_e_lote_aberto.py`.

## Gatilho de revisão

- O WAL retido pelo slot passar de **512 MB** (metade do limite) em operação normal: significa que o CDC não está rodando na frequência prevista. Medir com `python -m aberto cdc`, que imprime o WAL retido.
- A origem passar de **1 milhão de linhas** em `estoque_saldo`, ou o lote passar de **5 minutos** (a meta do ADR 1): rever a partição (ano → ano e mês) e a leitura completa da origem.
- Um consumidor precisar do dado em menos de **1 hora**: o *polling* horário deixa de servir. Avaliar a conexão de replicação contínua (`START_REPLICATION`) ou o Debezium (alternativa D).
- O `conferir` acusar diferença entre o espelho e a origem depois de uma execução completa do CDC: é defeito de captura, e a semântica declarada aqui deixa de valer.
