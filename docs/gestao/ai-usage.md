# AI-USAGE.md — Squad [13]

Registro de uso de assistentes e agentes de IA no Projeto Integrado.

Este arquivo cumpre a [Política de Uso de IA](https://unb-bd2.github.io/Disciplina/uso-de-ia/)
da disciplina. Ele não é confissão nem formalidade: é o mesmo tipo de registro
que um ADR faz para decisões de arquitetura.

**Duas regras de forma.** Escreva **no momento do uso**, não na véspera da
Entrega — registro reconstruído de memória sai impreciso, e imprecisão aqui é o
que a política pune. E versione junto com o código: uma entrada por commit
relevante é melhor que um resumo mensal.

**Não precisa registrar** autocompletar de editor, correção ortográfica ou
tradução. Registre o que produziu artefato ou mudou uma decisão.

---

## Entradas

### 2026-09-12 — script de download dos datasets do dados.unb.br

- **Ferramenta:** [Claude, opus 5.5]
- **Onde:** [codigos/baixar_dados.py]
- **O que foi pedido:** [Criar um script para baixar os dados do site da UnB que iremos usar.]
- **O que foi aproveitado:** [Tudo.]
- **Como foi verificado:** [Testamos nas nossas máquinas para ver se as instruções funcionavam]
- **Quem revisou:** [Samara Letícia]

### 2026-09-28 — README com as instruções do Docker

- **Ferramenta:** [Claude, opus 5.5]
- **Onde:** [README.md]
- **O que foi pedido:** [Criar um readme para o projeto que explique como rodar o docker do projeto.]
- **O que foi aproveitado:** [Tudo.]
- **Como foi verificado:** [Testamos nas nossas máquinas para ver se as instruções funcionavam]
- **Quem revisou:** [Samara Letícia]

### 2026-09-28 — levantamento do que faltava para a E1

- **Ferramenta:** Claude (opus 5.5), em modo agente com acesso de leitura à pasta do repositório
- **Onde:** nenhum arquivo; resultado usado para planejar a E1
- **O que foi pedido:** comparar o repositório com o enunciado da E1 e listar o que faltava.
- **O que foi aproveitado:** a lista de pendências (migrações, carga no banco, falha silenciosa no download, pergunta de gestão, ADR, diário).
- **Como foi verificado:** conferimos item a item com a página da E1.
- **Quem revisou:** Samara Letícia


### 2026-10-19 — backlog do produto

- **Ferramenta:** Claude (sonnet 5.5), em modo agente com acesso ao repositório
- **Onde:** docs/gestao/backlog.md e docs/_sidebar.md
- **O que foi pedido:** escrever o backlog do produto (requisitos do que esperamos ter construído no fim da disciplina), a partir da pergunta de gestão, das fontes de dados, do que o repositório já tem e dos enunciados da E2, E3 e E4. Uma primeira versão tratava só do aceite da E2 e foi descartada.
- **O que foi aproveitado:** a estrutura (histórias, requisitos de dados e não funcionais, fora do escopo) e a situação de cada item. As prioridades e a divisão em requisitos são sugestões da ferramenta, a revisar pela Squad.
- **Como foi verificado:** a situação de cada item foi conferida contra o repositório e o banco; as etapas E2, E3 e E4 foram conferidas com os enunciados colados pela Squad; a pergunta de gestão e o tema do quinto ADR ainda precisam ser definidos.
- **Quem revisou:** Magno

### 2026-10-19 — subir o ambiente Docker no GitHub Codespaces
- **Ferramenta:** Claude (opus 5.5), no Cowork, como assistente de diagnóstico; os comandos foram executados por nós no terminal
- **Onde:** nenhum arquivo do repositório; ambiente de execução
- **O que foi pedido:** ajuda para rodar inspecionar_bruto.py e medir_adr0001.py. Os problemas, em ordem:
No Windows, rodar os scripts com o Python local falhava (python3 inexistente e falta do psycopg). A orientação foi rodar pelo Docker, como o README indica.
O Docker Desktop não abria (Virtualization support not detected). Seguimos a sugestão de usar o GitHub Codespaces em vez de mexer na BIOS.
No Codespaces, o primeiro docker compose up falhou porque o Docker ainda estava iniciando. Depois disso, o Flyway (migrate) ficou preso em Connect timed out tentando falar com o db.
A rede do Compose foi recriada com docker compose down e um novo docker compose up --build.
- **O que foi aproveitado:**
o diagnóstico (comandos colados juntos se atropelando; rede do Compose criada com o Docker ainda iniciando);
a sequência de comandos down/up;
o hábito de rodar um comando por vez e salvar saídas em arquivo (> medicao.txt).
- **Como foi verificado:** pelos logs: migrate-1 exited with code 0 com a migração V1 aplicada e o download dos 453 arquivos sem falhas.
- **Quem revisou:** Samara Letícia

### 2026-11-08 — busca semântica (embeddings + pgvector) para candidatos CATMAT

- **Ferramenta:** Claude (modelo configurado: claude-opus-5-5), em modo agente, num ambiente de nuvem com cópia do repositório; os commits da branch `busca-semantica-catmat` foram feitos pelo agente com a autoria de quem pediu
- **Onde:** `db/Dockerfile`, migrações Flyway, `codigos/semantica/`, `codigos/medir_adr0005.py`, `codigos/validacao_e_cobertura_precos.py`, `docker-compose.yml`, `.env.example`, `codigos/requirements.txt`, `testes/`, `docs/dados-e-pipeline/semantica.md`, ADRs 0005–0008 e README
- **O que foi pedido:** avaliar o repositório e implementar, em commits incrementais, a normalização das descrições, os embeddings, o armazenamento e a busca por cosseno no PostgreSQL com pgvector, a integração com raw/bronze/prata (branch `configuracao_do_dbt`) e com o Docker Compose, com testes e documentação
- **O que foi aproveitado:** a imagem do banco com pgvector, as migrações V2 e V3, o pacote `codigos/semantica/` (normalização, embeddings e busca por cosseno), `medir_adr0005.py`, o ADR 0005 e a documentação da busca. Tudo entrou na `main` em 08/11 e foi a base da busca híbrida de 10/11.
- **Como foi verificado:** pelo agente, no ambiente dele: 143 testes automatizados (PostgreSQL 16 + pgvector 0.8.7 compilado localmente), incluindo a normalização sobre as 2.327 descrições reais de `seeds/materiais_normalizados.csv` (que revelou e levou a corrigir um erro com entidades HTML em maiúsculas); fluxo raw → dbt build → `python -m semantica` sobre a amostra escrita à mão; teste da biblioteca sentence-transformers real com um modelo de pesos aleatórios (o modelo real não pôde ser baixado); medições do ADR 0005 com vetores aleatórios no volume do domínio (que levaram a trocar o índice HNSW pela busca exata). **Não verificado:** build das imagens Docker, execução com o modelo real e com os dados reais, qualidade dos candidatos
- **Quem revisou:** [pendente]

### 2026-11-10 — busca híbrida, decisões por agentes de IA e compras públicas

- **Ferramenta:** Claude Code (claude-opus-5-5), em modo agente na máquina de magnluiz; nas decisões de correspondência, subagentes Claude Sonnet (rodada de 08/11/2026)
- **Onde:** `db/migrations/V4__semantica_busca_hibrida.sql` e `V5__semantica_revisao_por_material.sql`, `codigos/semantica/` (`reordenacao.py`, `decisoes.py`, `medir_referencia.py`, `decisoes/`, `referencia/`, ajustes em `correspondencia.py`, `fontes.py` e `__main__.py`), `codigos/inserir/baixar_compras.py`, `codigos/inserir/baixar_catalogo_catmat.py` (novas tentativas), `codigos/banco_de_dados/inserir_dados_na_camada_raw.py`, `models/` (compras), `dbt_project.yml`, `docker-compose.yml`, `testes/`, ADR 0006 e documentação
- **O que foi pedido:** levar para a estrutura da `main` (depois do PR #11) o trabalho da branch local `feature/banco-vetorial-pgvector`: reordenação híbrida com rapidfuzz, as decisões de correspondência e a ingestão das compras públicas nas camadas raw, bronze e prata
- **Decisões de correspondência:** os 2.394 materiais da carga anterior foram decididos por agentes Claude Sonnet em lotes de ~100, com os candidatos da busca híbrida; cada lote tinha ~6 materiais do conjunto de referência (150 materiais rotulados pelo Claude Opus, com 7 rótulos corrigidos após inspeção) escondidos como controle. Concordância de 80% (119/149). As decisões foram convertidas para a chave da Prata nova (`descricao_normalizada`), resultando em 2.306 materiais; materiais que a normalização uniu tiveram os códigos somados
- **O que foi aproveitado:** a reordenação híbrida, a importação das 2.306 decisões, a coleta de compras nas camadas raw, bronze e prata e o ADR 0006 (commits `43afc8a`, `34848a3` e `fc2b4f8`, na `main` em 10/11). As decisões dos agentes continuam sem conferência humana (plano do ADR 0006).
- **Como foi verificado:** 174 testes automatizados com PostgreSQL + pgvector (os 143 anteriores, 3 ajustados para fixar o método por cosseno, e 31 novos); cadeia completa do `docker compose` num banco vazio com dados reais (CATMAT completo, modelo real): dbt 79/79 e 14/14, busca híbrida em 2.306 materiais, importação das 2.306 decisões sem recusa, 41.514 compras na Prata; medição no conjunto de referência (`python -m semantica.medir_referencia`).
- **Quem revisou:** Magno Luiz


### 2026-11-24 — revisão do pipeline e da camada semântica, confiabilidade, painel e governança da E4

- **Ferramenta:** Claude Code (claude-sonnet-5-5), em modo agente na máquina de magnluiz
- **Onde:** `docker-compose.yml` e `codigos/semantica/` (`validacao.py`, `__main__.py`), `macros/metricas.sql`, `models/ouro/` (`qualidade_dados`, `resumo_correspondencia`, `metrica_mensal`, `catalogo_metrica`), `models/reverso/`, `db/migrations/V11` e `V12`, `codigos/reverso/`, `codigos/gerar_catalogo.py`, `painel/`, `docs/governanca/`, `docs/adr/0010` a `0012` e `revisao-dos-gatilhos.md`, `docs/gestao/diario/retrospectiva-e4.md`
- **O que foi pedido:** revisar a camada semântica e a ordem do pipeline, analisar a confiabilidade dos dados, expandir o painel com a paleta da UnB e preparar a E4 (camada de métricas, ETL reverso, catálogo e linhagem, LGPD, controle de acesso, ADRs e retrospectiva)
- **O que foi aproveitado:** a camada de métricas, o ETL reverso, as migrações V11 a V13, o catálogo gerado, as páginas de governança, o painel com a paleta da UnB, os ADRs 0010 a 0012, a revisão dos gatilhos e o rascunho da retrospectiva (merge do PR #18, 24 e 25/11). As medições dos ADRs 0005, 0010 e 0011 foram refeitas com a carga real em 24/11 (`df5703b`).
- **Como foi verificado:** dbt `build` num PostgreSQL local com o estoque real (39 arquivos) e compras e correspondências **sintéticas** (só para exercitar o painel); testes de acesso com usuários do banco; teste do painel na imagem Docker. Medição de fornecedor na API pública (60 códigos). A análise de confiabilidade do estoque usa os arquivos reais; a de compras e correspondência não foi medida com a carga real nesta rodada. Os textos de LGPD e dos ADRs são rascunhos que a Squad precisa validar
- **Quem revisou:** [pendente]

### 2026-11-25 — alinhamento e revisão do dicionário de dados

- **Ferramenta:** Copilot SDK no VS Code
- **Onde:** `docs/modelagem/dicionario-de-dados.md`
- **O que foi pedido:** reconciliar o dicionário com as migrações V7 a V13 e com as tabelas reais da E4; corrigir `prata.material`; incluir `raw.compras_coleta`, `raw.catmat_coleta` e as seeds; registrar a minimização de dados do fornecedor em `raw.compras`; remover a duplicação de `candidato_catmat`; agrupar o que pertence à camada de busca e mover candidatos, decisões e visões para a seção da camada Prata; numerar e organizar todas as tabelas pelas camadas; padronizar setas e autores das seções HTML.
- **O que foi aproveitado:** os ajustes foram aplicados ao dicionário, com 40 tabelas numeradas consecutivamente de 1 a 40. Foram mantidas as seções `raw`, `bronze`, `prata`, `busca`, `ouro` e `reverso`; `prata.candidato_catmat` ficou na Prata, sem uma duplicação reservada fora da sequência. Também foram descritas as seeds `materiais_normalizados`, `excecoes_qualidade` e `acesso_almoxarifado`, as tabelas de métricas e qualidade da Ouro e as tabelas do ETL reverso.
- **Como foi verificado:** conferência das migrações e das tabelas reais com o PostgreSQL; busca por referências antigas e duplicadas no dicionário; conferência das seções de HTML, das setas e dos autores; validação de que não havia números de tabela repetidos, com intervalo consecutivo de 1 a 40; `git diff --check` sem erros de whitespace.
- **Quem revisou:** [pendente]

### 2026-12-08 — levantamento de pendências; origem OLTP, lote e CDC para Delta Lake; documentação

- **Ferramenta:** Claude (claude-opus-5-5), em modo agente no app Claude, com acesso à pasta do repositório no computador de quem pediu e a uma cópia do repositório num ambiente de nuvem para testar
- **Onde:** `codigos/oltp/`, `codigos/aberto/` (novo), `db/migrations/V14__publicacao_cdc_da_origem.sql`, `docker-compose.yml` (serviços `origem`, `lote_aberto`, `cdc`; `wal_level=logical` no `db`), `Makefile`, `.env.example`, `orquestracao/definicoes.py`, `testes/teste_cdc_e_lote_aberto.py`; documentação: ADRs 0002 (preenchido), 0003, 0008, 0009 e 1, `revisao-dos-gatilhos.md`, `docs/dados-e-pipeline/lago-aberto-e-cdc.md`, diário das semanas 07 a 13 (reconstituído), retrospectiva, backlog, README, `AI-USAGE.md` e `docs/diario/` na raiz
- **O que foi pedido:** verificar as pendências do projeto contra os requisitos do Projeto Integrado e, em seguida, fechar as que não dependem de decisão da Squad. A Squad escolheu: implementar o CDC "enxuto" (decodificação lógica nativa + Delta Lake, sem Debezium), não integrar a branch `dashboard` agora e corrigir a documentação sem commit
- **O que foi aproveitado:** o código, as migrações e a documentação listados em *Onde*; as decisões dos ADRs (status e gatilhos de 0004, 0006 e 0007) e o descarte da branch `dashboard` foram tomados pela Squad.
- **Como foi verificado:** no ambiente de nuvem, com PostgreSQL 16 local (`wal_level=logical`) e as migrações V1 a V14: carga da origem com a amostra de `testes/dados/amostra` (idempotente; rejeição de preço negativo e material vazio); lote (2ª execução sem gravar; mês atrasado gravado sozinho); CDC com queda simulada (4 mudanças relidas, 0 duplicadas) e `conferir` (espelho igual à origem linha a linha); volume sintético de 81.075 linhas para as medições do ADR 0002; 11 testes novos passando; a suíte existente com as mesmas 18 falhas antes e depois da V14 (falhas do ambiente: pgvector 0.6 e sem PyTorch); definições do Dagster carregadas. **Não verificado:** build das imagens Docker e `docker compose up` (o ambiente não alcança o Docker Hub nem o dados.unb.br), execução com a carga real. As semanas 07 a 13 do diário foram reconstituídas do histórico do git e trazem o aviso no topo
- **Quem revisou:** [pendente]

### AAAA-MM-DD — [o que estava sendo feito]

- **Ferramenta:**
- **Onde:**
- **O que foi pedido:**
- **O que foi aproveitado:**
- **Como foi verificado:**
- **Quem revisou:**

---
