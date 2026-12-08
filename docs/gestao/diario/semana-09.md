# Semana 09 — Camadas raw, bronze e prata com dbt; busca semântica

**Período:** 03/11/2026 a 09/11/2026
**Entrega relacionada:** E3
**Participantes:** Matheus, Israel, Samara e Magno

> **Registro reconstituído em 08/12/2026** a partir do histórico do git, dos ADRs e dos documentos datados, com assistente de IA ([uso de IA](gestao/ai-usage.md)). O diário desta semana não foi escrito no momento. *O que surpreendeu* reúne o que aparece nos commits e documentos da semana; a Squad deve conferir e completar.

## Objetivo da semana

Montar a camada analítica sobre o novo tema: raw em JSONB, transformação com dbt em bronze e prata, normalização das descrições e busca de candidatos CATMAT por similaridade.

## O que foi feito

| Tarefa | Responsável | Status | Evidência (PR, commit, arquivo) |
|---|---|---|---|
| Diagrama de arquitetura v2.0/2.1 e dicionário bronze/prata | Matheus e Israel | ✅ concluído | `97aad31` (04/11), `8f0f92e`, `0c0e5ee` (05/11) |
| ADR 0004 (adotar estoque + preços públicos) e reestruturação da documentação | Matheus | ✅ concluído | `cf7496a`, `bddef8f` (05/11) |
| Projeto dbt: raw em JSONB, modelos e testes da bronze e da prata, macros | Israel | ✅ concluído | `052cdd3` a `c4245f9` (07/11) |
| Normalização das descrições e seed `materiais_normalizados` | Matheus e Israel | ✅ concluído | `6a9bcb9`, `100d5a2`, `c562d6e` (08/11) |
| Busca semântica: pgvector, embeddings, busca por cosseno, ADR 0005 | Samara (com agente de IA) | ✅ concluído | `d62bbe2` a `5801f46` (08/11) — `codigos/semantica/`, `docs/adr/0005-busca-semantica-com-pgvector.md` |
| Remoção de `carregar.py` e scripts não usados; compose unificado | Israel | ✅ concluído | `4f7161f`, `1858de5` (09/11) |

## O que foi medido

- 2.327 descrições distintas no estoque viram 2.306 depois da normalização (`seeds/materiais_normalizados.csv`).
- ADR 0005: a busca exata ficou no mesmo patamar do índice HNSW no volume do domínio, e o índice foi removido (`4a71f3c`). A medição usou vetores aleatórios.

## Decisões tomadas

- [ADR 0004](adr/0004-adotar-dados-de-estoque-e-precos-publicos.md): estoque + preços públicos como foco.
- [ADR 0005](adr/0005-busca-semantica-com-pgvector.md): embeddings no pgvector, com busca exata.
- A remoção de `carregar.py` desfez, sem ADR, a regra do [ADR 0003](adr/0003-validacao-de-volume-na-carga_1.md). Registrado na revisão de 08/12.

## Problemas e como foram resolvidos

- A normalização com entidades HTML em maiúsculas (`&AACUTE;`) gerava descrições erradas, e a verificação com as 2.327 descrições reais pegou o erro (`c1bc0bb`).

## O que surpreendeu

- **Entidades HTML em maiúsculas.** O portal grava `ESFEROGR&AACUTE;FICA`, que o `html.unescape` não reconhece. A normalização só ficou certa depois de rodar sobre as 2.327 descrições reais (`c1bc0bb`).
- **O índice HNSW não compensou.** No volume do domínio, a busca exata ficou no mesmo patamar, e o índice foi removido (`4a71f3c`, ADR 0005).
- **Ajustes de esquema na raw.** O campo do documento bruto mudou para `JSONB` (`dd01436`), e a raiz do projeto estava errada nos scripts movidos para `inserir/` (`c08ef14`).
- **A regra do ADR 0003 sumiu junto com o `carregar.py`** (`4f7161f`), sem atualização do ADR.

## Uso de IA na semana

- Busca semântica implementada por agente de IA em ambiente de nuvem ([registro de 08/11](gestao/ai-usage.md)).

## Próximos passos

- [x] Integrar compras públicas e busca híbrida — Magno (10/11)
- [ ] Medição do ADR 0005 com vetores reais (feita em 24/11)
