# 0009 — Gravar respostas das APIs diretamente na camada raw

- **Status:** aceito
- **Data:** 2026-11-23
- **Decisores:** equipe SIGMA-UnB
- **Substitui parcialmente:** decisão I do [ADR 0006](0006-busca-hibrida-e-decisoes-por-agentes.md), que armazenava respostas de compras em arquivos antes da carga.

## Contexto

O Compose baixava os dados das APIs para arquivos JSON locais e, em uma etapa
separada, relia esses arquivos para inserir os documentos na raw. Isso exigia
montar a pasta `dados/` nos containers e deixava a retomada da coleta de
compras dependente de um cache no computador.

## Decisão

- Estoque, CATMAT e compras são gravados diretamente nas tabelas `raw` assim
  que a resposta completa da fonte está disponível.
- O conteúdo é mantido em memória somente durante o processamento. O hash do
  payload preserva a deduplicação idempotente que a carga por arquivos já
  oferecia.
- Cada código CATMAT consultado para compras recebe um checkpoint em
  `raw.compras_coleta`, inclusive quando a API não retorna registros. A
  resposta e o checkpoint são confirmados na mesma transação; execuções
  seguintes retomam pelos códigos pendentes.
- Dados não completos por limite de páginas não recebem checkpoint nem são
  gravados como resultado final.
- `dados/` deixa de ser dependência dos serviços de ingestão e compras no
  Compose. A classe de carga por arquivos permanece disponível para cargas
  manuais e compatibilidade.

## Consequências

- O PostgreSQL passa a ser o armazenamento durável e o ponto de retomada da
  ingestão automatizada.
- O CATMAT completo e a resposta de cada código de compras ainda são
  acumulados em memória antes da gravação, mantendo o grão atual da raw.
- Se o processo parar enquanto baixa um catálogo ou um código de compras, essa
  unidade lógica é baixada novamente; unidades já confirmadas permanecem no
  banco.
- Os documentos JSON existentes continuam compatíveis com os modelos Bronze.
- A instalação local do banco precisa ser versionada pela migração V7 para
  criar a tabela de checkpoints.

## Alternativas consideradas

### A. Opção nula: manter o download em arquivos JSON locais e a carga por arquivo

- **Prós:** os arquivos ficam disponíveis para inspeção manual, e a carga pode
  ser refeita sem a API.
- **Contras:** a retomada da coleta de compras dependia de um cache na máquina
  de quem rodou. Em máquina limpa (o critério de reprodutibilidade da
  disciplina), não havia de onde retomar. A pasta `dados/` precisava ser
  montada em mais serviços.

### B. Gravar em arquivos no lago aberto (Parquet) antes do banco

- **Prós:** formato aberto já na entrada.
- **Contras:** duas cópias da resposta bruta e um passo a mais. O formato
  aberto foi resolvido depois, a partir da origem OLTP ([ADR
  0002](adr/0002-mecanismo-de-ingestao-e-formato-aberto.md)).

### C. Gravar direto na raw, com checkpoint por unidade (escolhida)

## Medição

Carga real de 10/11/2026 ([caracterização da
carga](dados-e-pipeline/caracterizacao-da-carga.md)):

| Medida | Valor |
|---|---|
| Códigos CATMAT consultados para compras | 3.388, todos com checkpoint em `raw.compras_coleta` |
| Documentos de compras na raw | 2.459 (os outros códigos não tinham compras na janela) |
| Retomada | uma execução retomou **930 códigos pendentes** em 10 min 05 s, sem rebaixar os já confirmados, e terminou com 0 falhas finais apesar de respostas HTTP 429 |
| `ingest` com o CATMAT já no banco | 12 s (39 recursos de estoque; o CATMAT de 346.546 itens foi reconhecido no cache da raw) |
| Download frio do CATMAT | mais de 20 min (relato da Squad; não medido nesta execução) |

## Gatilhos de revisão

- Uma resposta de API passar de **500 MB** em memória (hoje o maior documento
  é o CATMAT, com 149 MiB na Bronze): gravar em partes.
- Uma execução de `compras` precisar refazer mais de **10% de códigos já
  confirmados**: o checkpoint não está cumprindo o papel.
- A Squad precisar inspecionar as respostas brutas fora do banco com
  frequência: voltar a exportar para arquivo (alternativa A) como saída, não
  como entrada.
