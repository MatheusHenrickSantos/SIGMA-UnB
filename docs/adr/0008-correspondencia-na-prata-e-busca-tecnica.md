# 0008 — Guardar correspondências na Prata e separar os artefatos técnicos da busca

- **Status:** aceito
- **Data:** 2026-11-23
- **Decisão:** manter candidatos e revisões como dados da Prata; mover vetores e metadados da busca para o schema técnico `busca`.

## Contexto

O schema `semantica` foi criado para a busca de similaridade entre materiais do
estoque e itens CATMAT. Seu conteúdo não é uma camada semântica analítica de
consumo. O projeto pode criar essa camada após a Ouro no futuro, então usar o
mesmo nome para o armazenamento operacional da busca causaria ambiguidade.

Além disso, os objetos misturavam dados com papéis diferentes: vetores e
execuções dependem do algoritmo; candidatos e decisões descrevem a relação de
negócio material–CATMAT. O diagrama da arquitetura já posiciona
`candidatoCatmat` na Prata.

## Decisão

- O schema `busca` guarda `descricao`, `modelo_embedding`, `embedding` e
  `execucao_correspondencia`. São registros técnicos usados pelo serviço Python
  e podem ser reconstruídos ou recalculados a partir das fontes da Prata.
- A Prata guarda `candidato_catmat`, `revisao_correspondencia` e
  `revisao_material`, além das visões de revisão e consumo. Candidatos são
  sugestões; revisões registram decisões de pessoas ou de agentes.
- `prata.v_item_aprovado` continua sendo a entrada da coleta de compras.
- O termo “camada semântica” fica disponível para a futura camada analítica
  posterior à Ouro. O serviço e o pacote Python podem continuar chamados
  `semantica`, pois implementam busca semântica.

## Consequências

- A migração V6 preserva os dados e move as tabelas existentes; migrações
  anteriores não são alteradas.
- Python escreve alguns objetos no schema `prata`, enquanto dbt escreve os
  modelos relacionais. Os nomes das relações permanecem separados para evitar
  colisões e cada processo continua dono dos objetos que cria.
- `busca.descricao` continua sendo um registro sincronizado das descrições e
  hashes usados para gerar embeddings e vincular revisões aos textos de origem.
- Código, fontes dbt, snapshots, documentação e consultas devem usar os novos
  schemas.

## Alternativas consideradas

### A. Opção nula: manter tudo no schema `semantica`

Não mexer em nada: vetores, execuções, candidatos e decisões continuam juntos em
`semantica`.

- **Prós:** nenhuma migração e nenhum risco de quebrar o pipeline que já
  funcionava.
- **Contras:** o nome colide com a camada semântica de métricas da E4 ([ADR
  0010](adr/0010-camada-semantica-de-metricas-em-macros-dbt.md)). Na
  retrospectiva, a confusão entre os dois "semântica" foi registrada como
  surpresa. As decisões de negócio (que material corresponde a que item CATMAT)
  ficariam fora das camadas que o dbt e o catálogo documentam.

### B. Mover tudo para `prata`

Seria tecnicamente possível, mas colocaria vetores específicos de um modelo e o
histórico operacional da busca junto aos dados de correspondência.

- **Contras:** 881 MiB de artefatos técnicos (`busca.descricao` e
  `busca.embedding`) misturados a 24 MiB de candidatos. Trocar o modelo de
  embeddings mexeria na Prata.

### C. Separar por responsabilidade (escolhida)

Artefatos técnicos em `busca`; candidatos e decisões, que descrevem a relação
de negócio, na Prata.

## Medição

Números da carga real de 10/11/2026 ([caracterização da
carga](dados-e-pipeline/caracterizacao-da-carga.md)):

| Objeto | Schema depois da V6 | Linhas | Tamanho |
|---|---|---:|---:|
| `descricao` | `busca` | 253.299 | 378 MiB |
| `embedding` | `busca` | 253.298 | 503 MiB |
| `candidato_catmat` | `prata` | 46.120 (2 execuções) | 24 MiB |
| decisões importadas (`revisao_correspondencia` e `revisao_material`) | `prata` | 2.306 materiais | — |

97% do volume (881 de 905 MiB) é artefato técnico, recalculável a partir das
descrições e do modelo. Os 3% restantes são o que a análise consome e o que
precisa de catálogo, linhagem e controle de acesso (ADR 0012). A V6 move as
tabelas com `ALTER ... SET SCHEMA`, sem copiar dados.

## Gatilhos de revisão

- O painel ou o ETL reverso passar a ler direto de `busca`: o schema técnico
  virou consumo e precisa das mesmas garantias da Prata.
- Os artefatos de `busca` passarem de **2 GiB** (hoje 881 MiB), por exemplo
  com um modelo de embeddings maior: avaliar levá-los para fora do PostgreSQL.
- Uma segunda busca (outro catálogo além do CATMAT) precisar dos mesmos
  objetos: rever se `busca` deve ser particionado por catálogo.
