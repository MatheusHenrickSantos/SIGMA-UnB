# Semana 10 — Entrega E3: modelo estrela, compras e orquestração

**Período:** 10/11/2026 a 16/11/2026
**Entrega relacionada:** E3
**Participantes:** Matheus, Israel, Samara e Magno

> **Registro reconstituído em 08/12/2026** a partir do histórico do git, dos ADRs e dos documentos datados, com assistente de IA ([uso de IA](gestao/ai-usage.md)). O diário desta semana não foi escrito no momento. *O que surpreendeu* reúne o que aparece nos commits e documentos da semana; a Squad deve conferir e completar.

## Objetivo da semana

Fechar a E3: camada ouro em modelo estrela com testes, painel e orquestração; integrar a busca híbrida, as decisões de correspondência e as compras públicas.

## O que foi feito

| Tarefa | Responsável | Status | Evidência (PR, commit, arquivo) |
|---|---|---|---|
| Busca híbrida (cosseno + trigramas + rapidfuzz) e importação de decisões | Magno (com agente de IA) | ✅ concluído | `43afc8a` (10/11) — ADR 0006 |
| Compras públicas em raw, bronze e prata | Magno | ✅ concluído | `34848a3` (10/11) |
| Camada ouro (estrela), testes de volume e distribuição, painel, Dagster | Magno | ✅ concluído | `fc2b4f8` (10/11) — ADR 0007, tag `e3` |
| Camada ouro e camada semântica no dicionário de dados | Magno e Samara | ✅ concluído | `82606fe`, `2c1a599` (15/11), `54dd0f2` (16/11) |
| Diagrama de arquitetura atualizado | Matheus | ✅ concluído | `446034d` (16/11) |

## O que foi medido

- 2.306 materiais decididos por agentes (Claude Sonnet), com concordância de 80% (119/149) no conjunto de referência.
- 41.514 compras na prata, na janela de 01/07 a 31/12/2025.
- Top-1 da busca híbrida em 59,2%, abaixo do limiar de 70% do ADR 0006.

## Decisões tomadas

- [ADR 0006](adr/0006-busca-hibrida-e-decisoes-por-agentes.md): busca híbrida e decisões por agentes.
- [ADR 0007](adr/0007-modelo-estrela-para-comparacao-de-precos.md): modelo estrela, grão material × almoxarifado × mês, dbt + Dagster.

## Problemas e como foram resolvidos

- A E3 foi concentrada num único dia (10/11) e num único autor, o que repete o padrão de entrega de véspera da E2.

## O que surpreendeu

- **A busca semântica lia a Prata errada** depois da troca de chave dos materiais, e o download do CATMAT também precisou de correção no mesmo dia da entrega (`2a647c2`).
- **Decisões presas à normalização antiga.** A sincronização recusou 236 linhas do CSV de decisões dos agentes, que ainda usavam descrições anteriores à normalização atual ([caracterização da carga](dados-e-pipeline/caracterizacao-da-carga.md)).
- **A API de compras devolve HTTP 429** sob carga, e a coleta precisou de novas tentativas para terminar.

## Uso de IA na semana

- [Registro de 10/11](gestao/ai-usage.md): busca híbrida, decisões por agentes e compras.

## Próximos passos

- [ ] Conferir por pessoas as correspondências (0 conferidas até 08/12)
- [x] Revisão dos ADRs 0006 e 0007 (aceitos em 08/12)
