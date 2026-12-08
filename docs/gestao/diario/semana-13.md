# Semana 13 — Levantamento de pendências; CDC e lago aberto na main

**Período:** 01/12/2026 a 08/12/2026
**Entrega relacionada:** E4 (pendências)
**Participantes:** Matheus, Israel, Samara e Magno

> **Registro reconstituído em 08/12/2026** a partir do histórico do git, dos ADRs e dos documentos datados, com assistente de IA ([uso de IA](gestao/ai-usage.md)). O diário desta semana não foi escrito no momento. *O que surpreendeu* reúne o que aparece nos commits e documentos da semana; a Squad deve conferir e completar.

## Objetivo da semana

Comparar o repositório com os requisitos do Projeto Integrado e fechar o que faltava. O mais grave era o requisito obrigatório de CDC e formato aberto, que nunca chegou à `main`.

## O que foi feito

| Tarefa | Responsável | Status | Evidência (PR, commit, arquivo) |
|---|---|---|---|
| Levantamento das pendências contra os requisitos | agente de IA, a pedido da Squad | ✅ concluído | conversa de 08/12; [registro de uso de IA](gestao/ai-usage.md) |
| Origem OLTP populada a partir de `raw.estoque` | agente de IA | ✅ concluído | `codigos/oltp/carregar_origem.py`, serviço `origem` |
| Lote para Delta Lake (Parquet ZSTD) e CDC por decodificação lógica | agente de IA | ✅ concluído | `codigos/aberto/`, V14, serviços `lote_aberto` e `cdc`, [ADR 0002](adr/0002-mecanismo-de-ingestao-e-formato-aberto.md) |
| ADR 0002 preenchido; ADRs 0003, 0008, 0009 e 1 completados | agente de IA; aceitos pela Squad | ✅ concluído | `docs/adr/` |
| Diário das semanas 07 a 13 reconstituído | agente de IA | ✅ rascunho | este arquivo e os anteriores |

## O que foi medido

- Formato (volume sintético de 81.075 linhas): Parquet ZSTD 139 kB, Snappy 185 kB, CSV 9.269 kB.
- CDC: 2.084 mudanças em 0,65 s; 25.108 em 1,5 s. Espelho igual à origem linha a linha.
- Uma queda simulada antes de avançar o slot: 4 mudanças relidas, 0 duplicadas.

## Decisões tomadas

- [ADR 0002](adr/0002-mecanismo-de-ingestao-e-formato-aberto.md): Delta Lake + lote por mês + CDC nativo (pgoutput).
- ADRs 0002, 0005, 0006, 0007, 0010, 0011 e 0012 aceitos; decisões dos gatilhos de 0004 (manter o escopo), 0006 (plano de mitigação) e 0007 (grão mensal sem fornecedor).
- Branch `dashboard` (Phoenix) descartada da `main`: a migração V11 dela colide com a V11 da `main` e apaga o OLTP (motivos no [backlog](gestao/backlog.md)).

## Problemas e como foram resolvidos

- A `e2-entrega`, onde estavam o CDC e o Delta originais, não existe no remoto nem em nenhum clone conhecido.

## O que surpreendeu

- **A primeira impressão digital do lote não pegava tudo.** Com número de linhas, soma do valor e última carga, uma correção que só devolvia o saldo ao valor anterior não mudava a impressão, e o mês não era regravado. A impressão passou a ser o md5 do conteúdo do mês.
- **Leitura do Delta.** O motor `datafusion` do `to_pyarrow_table` travou na leitura local, e o motor `pyarrow` está marcado como obsoleto. A leitura passou a ser `to_pyarrow_dataset().to_table()`.
- **Um mês inteiro numa transação só.** 25.108 UPDATE numa transação chegam juntos ao CDC, porque o limite de leitura só é conferido no fim de cada commit. Coube em 1,5 s, mas é o ponto a observar se o volume crescer.
- **A `e2-entrega` não existe em nenhum lugar acessível:** nem no remoto, nem em clone conhecido. O CDC precisou ser refeito do zero.

## Uso de IA na semana

- Levantamento, implementação e rascunhos de documentação com Claude ([registro de 08/12](gestao/ai-usage.md)).

## Próximos passos

- [ ] Revisar e commitar as mudanças de 08/12
- [ ] Rodar `docker compose down -v && docker compose up --build` num clone limpo
- [ ] Criar a tag `e4`
- [ ] Conferência humana das correspondências (ADR 0006, passos 1 e 2)
