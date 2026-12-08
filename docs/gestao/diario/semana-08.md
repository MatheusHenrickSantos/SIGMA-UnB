# Semana 08 — Teste de viabilidade e nova modelagem

**Período:** 27/10/2026 a 02/11/2026
**Entrega relacionada:** E3
**Participantes:** Matheus, Israel, Samara e Magno

> **Registro reconstituído em 08/12/2026** a partir do histórico do git, dos ADRs e dos documentos datados, com assistente de IA ([uso de IA](gestao/ai-usage.md)). O diário desta semana não foi escrito no momento. *O que surpreendeu* reúne o que aparece nos commits e documentos da semana; a Squad deve conferir e completar.

## Objetivo da semana

Documentar o teste de viabilidade do novo tema (estoque + preços públicos) e refazer a modelagem para ele.

## O que foi feito

| Tarefa | Responsável | Status | Evidência (PR, commit, arquivo) |
|---|---|---|---|
| Documentação do teste de viabilidade | Matheus | ✅ concluído | `d2abb3a` (31/10) — `docs/testes/teste-de-viabilidade.md` |
| Atualização da modelagem do sistema | Matheus | ✅ concluído | `e69ee7a` (01/11) |

## O que foi medido

- O [teste de viabilidade](testes/teste-de-viabilidade.md) descreve o procedimento (CATMAT por similaridade, preços por código, cobertura), mas não registra números da execução.

## Decisões tomadas

- O foco muda de demanda e gastos por unidade para comparação de preços com compras públicas. Formalizado no [ADR 0004](adr/0004-adotar-dados-de-estoque-e-precos-publicos.md), na semana seguinte.

## Problemas e como foram resolvidos

- Nenhum problema registrado no histórico.

## O que surpreendeu

- O endpoint de preços do Compras.gov.br não documenta filtro por intervalo de datas: o teste de viabilidade precisou baixar todos os registros de cada código e aplicar a janela localmente, na coluna `dataCompra` ([teste de viabilidade](testes/teste-de-viabilidade.md)). Isso pesou depois no tempo da coleta de compras.

## Uso de IA na semana

- Nenhum registro.

## Próximos passos

- [x] Escrever o ADR 0004 — Matheus (05/11)
