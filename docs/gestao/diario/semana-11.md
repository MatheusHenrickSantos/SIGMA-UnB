# Semana 11 — Raw direta e separação da busca

**Período:** 17/11/2026 a 23/11/2026
**Entrega relacionada:** E4
**Participantes:** Matheus, Israel, Samara e Magno

> **Registro reconstituído em 08/12/2026** a partir do histórico do git, dos ADRs e dos documentos datados, com assistente de IA ([uso de IA](gestao/ai-usage.md)). O diário desta semana não foi escrito no momento. *O que surpreendeu* reúne o que aparece nos commits e documentos da semana; a Squad deve conferir e completar.

## Objetivo da semana

Simplificar a ingestão (APIs direto na raw, sem arquivos locais) e separar os artefatos técnicos da busca das correspondências de negócio.

## O que foi feito

| Tarefa | Responsável | Status | Evidência (PR, commit, arquivo) |
|---|---|---|---|
| Coletas gravadas direto na raw, com checkpoint em `raw.compras_coleta` | Matheus | ✅ concluído | `9099db3` (23/11) — ADR 0009 |
| Cache persistente do CATMAT no banco | Matheus | ✅ concluído | `4a29832` (23/11) — V8 |
| Normalização centralizada e integrada à prata | Matheus | ✅ concluído | `865c6b3`, `3dee815` (23/11) |
| Schema `busca` (técnico) e correspondências na prata | Matheus | ✅ concluído | `93379dd` (23/11) — V6, ADR 0008 |
| Arquitetura e caracterização da carga atualizadas | Matheus | ✅ concluído | `5a243fe` (23/11) |
| Painel em Phoenix/Elixir (branch `dashboard`) | Israel | 🔄 fora da `main` | `5e83fc1`, `a432c10`, `96a5fa1` (23/11) |

## O que foi medido

- Carga de 10/11 ([caracterização](dados-e-pipeline/caracterizacao-da-carga.md)): 3.388 códigos consultados para compras, 2.459 documentos na raw, 346.546 itens CATMAT; uma retomada de 930 códigos pendentes levou 10 min 05 s.
- 881 MiB de artefatos técnicos (`busca`) contra 24 MiB de candidatos (prata).

## Decisões tomadas

- [ADR 0008](adr/0008-correspondencia-na-prata-e-busca-tecnica.md): correspondência na prata e schema `busca`.
- [ADR 0009](adr/0009-ingestao-direta-na-raw.md): gravar as APIs direto na raw.
- Os dois ADRs saíram sem opção nula, medição nem gatilho; completados em 08/12.

## Problemas e como foram resolvidos

- O trabalho foi feito numa branch (`feat/prata-correspondencias-busca-tecnica`) que só entrou na `main` em 24/11, com conflito em `models/fontes.yml`.

## O que surpreendeu

- **Dois documentos CATMAT na raw.** A V8 aproveitou o maior como cache inicial sem apagar o histórico menor, e a Bronze teve de escolher o catálogo atual sem duplicar códigos.
- **Conflito ao integrar a branch.** As fontes do dbt mudaram de `semantica` para `busca` e `prata`, e `models/fontes.yml` conflitou com o trabalho feito em paralelo.
- **A retomada funcionou na prática:** uma execução retomou 930 códigos pendentes sem rebaixar os já confirmados.

## Uso de IA na semana

- Nenhum registro na semana.

## Próximos passos

- [x] Integrar a branch da prata — Magno (24/11)
- [ ] Decidir sobre o painel Phoenix da branch `dashboard` (não integrado até 08/12)
