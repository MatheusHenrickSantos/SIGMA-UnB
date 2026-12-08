# Semana 12 — Entrega E4: métricas, ETL reverso e governança

**Período:** 24/11/2026 a 30/11/2026
**Entrega relacionada:** E4
**Participantes:** Matheus, Israel, Samara e Magno

> **Registro reconstituído em 08/12/2026** a partir do histórico do git, dos ADRs e dos documentos datados, com assistente de IA ([uso de IA](gestao/ai-usage.md)). O diário desta semana não foi escrito no momento. *O que surpreendeu* reúne o que aparece nos commits e documentos da semana; a Squad deve conferir e completar.

## Objetivo da semana

Fechar a E4: camada semântica de métricas, ETL reverso, catálogo e linhagem, LGPD, controle de acesso, revisão dos ADRs e retrospectiva.

## O que foi feito

| Tarefa | Responsável | Status | Evidência (PR, commit, arquivo) |
|---|---|---|---|
| Camada de métricas em macros dbt (`ouro.metrica_mensal`, `catalogo_metrica`) | Magno (com agente de IA) | ✅ concluído | `1e59d60`, `07d50bc` (24/11) — ADR 0010 |
| ETL reverso de alertas de preço (CSV + tabela com RLS) | Magno | ✅ concluído | `21dba01`, `e8d926c` (24/11) — ADR 0011 |
| LGPD: fornecedor removido na gravação, expurgo de cache; papéis e acesso | Magno | ✅ concluído | `07a9ce3`, `80d7ab2`, `ab5ec06`, `1b5a94b` (24/11) — V11 a V13, ADR 0012 |
| Catálogo gerado do dbt e linhagem | Magno | ✅ concluído | `7871099`, `1054b37` (24/11) |
| Painel: abas novas, busca de produto, tema da UnB, senha opcional | Magno | ✅ concluído | `940e0a2`, `2cbbc21`, `6eda460` (24/11) |
| Revisão dos gatilhos e retrospectiva | Magno | ✅ concluído | `1054b37`, `6c9c67f` (24/11) |
| Correções de exceções e decisões depois da carga do zero | Matheus e Magno | ✅ concluído | `74d8185`, `84aa806`, `91fc9d1` (24/11) |
| Dicionário de dados e diagramas de arquitetura e fluxo | Matheus | ✅ concluído | `3ed0523`, `4ea5e67`, `74fbd77` (25/11) |
| Painel Phoenix e remoção do OLTP legado (branch `dashboard`) | Israel | 🔄 fora da `main` | `36ffea8`, `8af380c` (26/11) |

## O que foi medido

- Camada de métricas: 13 métricas, 1 definição cada; ler um mês leva 0,085 ms, contra 2,7 ms recalculando.
- LGPD: 11 CPF nas 41.522 compras reais (gatilho do ADR 0012).
- Carga do zero: a `prata.estoque` do banco em uso tinha 35.458 linhas contra 39.183 na bronze; reconstruir do zero revelou exceções e decisões chaveadas pelo código antigo.

## Decisões tomadas

- [ADR 0010](adr/0010-camada-semantica-de-metricas-em-macros-dbt.md), [0011](adr/0011-etl-reverso-por-arquivo-e-tabela-com-destino-que-puxa.md) e [0012](adr/0012-governanca-lgpd-e-controle-de-acesso.md), todos "proposto".

## Problemas e como foram resolvidos

- Ver a [retrospectiva da E4](gestao/diario/retrospectiva-e4.md), itens 1 a 8.

## O que surpreendeu

- **Uma métrica com duas definições.** A cobertura de preço público era calculada de um jeito no painel e de outro no registro de qualidade.
- **A ordem do pipeline estava errada.** `transformar` construía `compras_bronze` antes de `raw.compras` existir, e os testes passavam sobre uma tabela vazia (`968ab2f`).
- **O banco em uso escondia defeitos.** A carga do zero mostrou 35.458 linhas na `prata.estoque` contra 39.183 na bronze, por causa da numeração incremental de `prata.material` (`74d8185`, `84aa806`).
- **CPF nas compras.** A amostra de 60 códigos só tinha CNPJ, mas as 41.522 compras reais tinham 11 CPF.
- Detalhes na [retrospectiva da E4](gestao/diario/retrospectiva-e4.md).

## Uso de IA na semana

- [Registro de 24/11](gestao/ai-usage.md) (revisão do pipeline e E4) e [de 25/11](gestao/ai-usage.md) (dicionário de dados).

## Próximos passos

- [ ] Tag `e4` (não criada até 08/12)
- [x] Revisão dos ADRs propostos (aceitos em 08/12)
- [x] Integrar ou descartar a branch `dashboard` (descartada em 08/12)
