# SIGMA-UnB

O SIGMA-UnB é uma plataforma de dados para apoiar a gestão de materiais e as decisões de compra da Universidade de Brasília. A análise proposta reúne três fontes:

| Fonte | Papel |
| :---: | :---- |
| Estoque do almoxarifado da UnB | Materiais, almoxarifados, saldos e preços registrados. |
| Catálogo de Materiais (CATMAT) | Códigos e descrições para apoiar a identificação dos itens. |
| Pesquisa de preços públicos | Registros de preços observados em compras da Administração Pública. |

> **Pergunta de gestão:** _Para quais materiais do estoque da UnB é possível encontrar um item correspondente no CATMAT e em compras públicas comparáveis, e quais apresentam as maiores diferenças entre o preço registrado no estoque e os preços dessas compras, por almoxarifado e período?_

A comparação depende de validar a correspondência do item e a equivalência de unidade e período. Os preços de compras públicas são referências de compras, não cotações de lojas nem prova, por si só, de sobrepreço.

O banco e o pipeline Docker descritos abaixo podem ser executados localmente, sem instalar PostgreSQL nem Python na máquina. O Compose baixa o estoque da UnB e o catálogo CATMAT, transforma esses dados, gera candidatos de correspondência e consulta as compras públicas dos itens aprovados. As respostas são gravadas diretamente no banco, sem arquivos de dados locais.

---

## Sumário

- [O que sobe](#o-que-sobe)
- [Pré-requisitos](#pré-requisitos)
- [Subir no Windows](#subir-no-windows)
- [Subir no Linux](#subir-no-linux)
- [O que deve aparecer](#o-que-deve-aparecer)
- [Verificar que funcionou](#verificar-que-funcionou)
- [Comandos do dia a dia](#comandos-do-dia-a-dia)
- [Configuração](#configuração)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Problemas comuns](#problemas-comuns)
- [Estado atual](#estado-atual)

---

## O que sobe

Um único comando sobe estes serviços, nesta ordem:

| Serviço | O que faz | Termina? |
| ------- | --------- | -------- |
| `db` | PostgreSQL 16 com a extensão pgvector (imagem construída em `db/Dockerfile`). | Não, fica rodando |
| `migrate` | Flyway: aplica os arquivos `db/migrations/V*.sql` em ordem, a partir do banco vazio. | Sim |
| `ingest` | Python: baixa o estoque e o catálogo CATMAT e grava no schema `raw`. | Sim |
| `origem` | Python: popula a origem transacional (OLTP: `public.material`, `almoxarifado`, `estoque_saldo`) a partir de `raw.estoque`, com registro de rejeitados ([lago e CDC](docs/dados-e-pipeline/lago-aberto-e-cdc.md)). | Sim |
| `lote_aberto` | Python: ingestão em lote da origem para o lago aberto em `dados/lago/origem` (Delta Lake, Parquet ZSTD, partição por ano); regrava só os meses que mudaram ([ADR 0002](docs/adr/0002-mecanismo-de-ingestao-e-formato-aberto.md)). | Sim |
| `cdc` | Python: captura de mudanças da origem por decodificação lógica (slot `pgoutput`) para `dados/lago/cdc/mudancas` e `dados/lago/espelho` ([ADR 0002](docs/adr/0002-mecanismo-de-ingestao-e-formato-aberto.md)). | Sim |
| `transformar` | dbt: `raw` → `bronze` → `prata` do estoque e do CATMAT, com os testes de dados (`dbt build`). Compras ficam para o `transformar_ouro`, pois `raw.compras` só é carregada depois. | Sim |
| `semantica` | Python: calcula embeddings e candidatos; vetores e execuções ficam em `busca`, candidatos e decisões ficam em `prata` ([detalhes](docs/dados-e-pipeline/semantica.md)). | Sim |
| `compras` | Python: baixa as compras públicas (Compras.gov.br) dos itens CATMAT aprovados e grava em `raw.compras`. | Sim |
| `transformar_ouro` | dbt: compras (`bronze.compras`, `prata.compra_publica`), snapshot da correspondência (SCD tipo 2) e camada ouro (fato e dimensões). | Sim |
| `painel` | Streamlit em http://localhost:8501: maiores diferenças entre o preço do estoque e o das compras públicas, por almoxarifado e mês ([camada ouro](docs/dados-e-pipeline/camada-ouro.md)). | Não, fica rodando |

Cada serviço só começa quando o anterior termina com sucesso: `db` → `migrate` → `ingest` → `transformar` → `semantica` → `compras` → `transformar_ouro` → `exportar`. Em paralelo, depois do `ingest`: `origem` → `lote_aberto` → `cdc`. O `painel` lê a camada ouro e fica no ar.

Para rodar agendado, com retry por etapa e backfill por mês, use a orquestração com Dagster ([orquestração](docs/dados-e-pipeline/orquestracao.md)): `DAGSTER_HOME=$PWD/orquestracao/instancia dagster dev -f orquestracao/definicoes.py`.

O catálogo CATMAT tem centenas de páginas e o `semantica` baixa um modelo de linguagem (~0,5 GB) e calcula os vetores na CPU. Para um teste rápido, use `CATMAT_MAX_PAGINAS=5` no `.env`.

---

## Pré-requisitos

| | Windows 10/11 | Linux |
|---|---|---|
| **Docker** | [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/) com backend WSL 2 | [Docker Engine](https://docs.docker.com/engine/install/) |
| **Docker Compose** | Já vem com o Docker Desktop | Plugin `docker-compose-plugin` (comando `docker compose`, com espaço) |
| **Git** | [Git for Windows](https://git-scm.com/download/win) | `git` do gerenciador de pacotes |
| **Internet** | Para baixar imagens, dados da UnB e CATMAT e o modelo de embeddings | Idem |

Não é preciso ter Python nem PostgreSQL instalados.

---

## Subir no Windows

Use o **PowerShell**.

1. **Abra o Docker Desktop** e espere o ícone indicar *Engine running*. Sem ele aberto, nenhum comando `docker` funciona.

2. **Clone o repositório e entre na pasta:**

   ```powershell
   git clone https://github.com/samarawwleticia/SIGMA-UnB.git
   cd SIGMA-UnB
   ```

3. **(Opcional) Crie o `.env`** — só se quiser trocar senha ou porta (veja [Configuração](#configuração)):

   ```powershell
   Copy-Item .env.example .env
   ```

4. **Suba tudo:**

   ```powershell
   docker compose up --build
   ```

---

## Subir no Linux

1. **Confirme que o Docker está rodando:**

   ```bash
   docker info > /dev/null && echo "Docker OK"
   ```

   Se der erro de permissão (`permission denied ... docker.sock`), adicione seu usuário ao grupo `docker` e abra um novo terminal:

   ```bash
   sudo usermod -aG docker $USER
   ```

   (Ou prefixe os comandos abaixo com `sudo`.)

2. **Clone o repositório e entre na pasta:**

   ```bash
   git clone https://github.com/samarawwleticia/SIGMA-UnB.git
   cd SIGMA-UnB
   ```

3. **(Opcional) Crie o `.env`:**

   ```bash
   cp .env.example .env
   ```

4. **Suba tudo:**

   ```bash
   docker compose up --build
   ```

   > Use `docker compose` (com espaço). O antigo `docker-compose` (com hífen) é a versão 1, descontinuada.

---

## O que deve aparecer

Os comandos são os mesmos nos dois sistemas daqui em diante. No terminal, cada linha vem prefixada pelo serviço (`db-1 |`, `migrate-1 |`, `ingest-1 |`):

1. Download das imagens e build do container Python — **só na primeira vez**, pode levar alguns minutos.
2. `db-1 | ... database system is ready to accept connections`
3. `migrate-1 | ...` — o Flyway lista as migrações aplicadas, e depois `migrate-1 exited with code 0`.
4. `ingest-1 | ...` — inicializa o schema `raw` e grava as respostas de estoque e CATMAT diretamente no banco.
   Em paralelo: `origem-1 | 11/2025: ... linhas gravadas`, `lote_aberto-1 | Lote em /app/dados/lago ...` e `cdc-1 | Slot sigma_cdc criado ...` (só na primeira vez) e `CDC: ... mudança(s)`.
5. `transformar-1 | ...` — executa `dbt deps` e `dbt build`.
6. `semantica-1 | ...` — calcula embeddings e candidatos CATMAT; na primeira execução baixa o modelo.
7. `compras-1 | ...` — consulta a API de compras públicas e salva cada código concluído em `raw.compras`; progresso e códigos sem resultados ficam registrados em `raw.compras_coleta`.
8. `transformar_ouro-1 | ...` — atualiza a camada Ouro.
9. **O terminal fica parado mostrando os logs do banco e do painel.** Isso é esperado: esses serviços continuam rodando. Para parar, `Ctrl+C`.

Para subir em segundo plano e liberar o terminal, use `docker compose up --build -d` e acompanhe com `docker compose logs -f`.

---

## Verificar que funcionou

**Estado dos serviços** — `migrate`, `ingest`, `transformar` e `semantica` devem aparecer como `Exited (0)` e `db` como `Up (healthy)`:

```bash
docker compose ps -a
```

**Banco e migrações** — abra o `psql` dentro do container:

```bash
docker compose exec db psql -U sigma -d sigma
```

Dentro do `psql`:

```sql
\dt *.*                                                  -- lista tabelas de todos os schemas
SELECT count(*) FROM raw.estoque;                        -- documentos JSON de estoque carregados
SELECT count(*) FROM raw.catmat;                         -- documentos JSON do catálogo carregados
SELECT count(*) FROM bronze.estoque;                     -- registros de estoque transformados
SELECT count(*) FROM prata.material;                      -- materiais normalizados
SELECT count(*) FROM prata.candidato_catmat;          -- candidatos gerados para revisão
SELECT count(*) FROM public.estoque_saldo;                -- origem OLTP: saldos por material, almoxarifado e mês
SELECT motivo, count(*) FROM public.carga_rejeitado GROUP BY 1;  -- linhas recusadas na origem
SELECT slot_name, confirmed_flush_lsn FROM pg_replication_slots; -- posição do CDC
SELECT version, description, success
  FROM flyway_schema_history ORDER BY installed_rank;    -- migrações aplicadas (existe após a 1ª)
\q                                                       -- sai
```

**Lago aberto e CDC** — `make lago` (ou `docker compose run --rm cdc ler`) lista as tabelas Delta em `dados/lago/`, com arquivos, linhas e compressão; `make demo-cdc` altera linhas na origem e mostra o efeito no lago.

`raw.estoque` e `raw.catmat` contam documentos JSON; `bronze.estoque` conta registros expandidos. `raw.compras_coleta` mostra os códigos consultados por janela. Para conectar de fora (DBeaver, pgAdmin, VS Code): host `localhost`, porta publicada (por padrão `5432`), banco e usuário `sigma`, senha configurada no `.env`.

---

## Comandos do dia a dia

**Atalhos (Linux e macOS):** `make` lista os comandos. Os principais:

| Para…                                         | Comando | Tempo medido |
|-----------------------------------------------|---------|--------------|
| Criar o `.env` com senhas aleatórias          | `make setup` | instantâneo |
| Subir tudo do zero                            | `make carga` | primeira carga: ver abaixo |
| Reimportar o CSV de decisões e refazer a ouro | `make decisoes` | **15 s** (antes: refazer a busca inteira, mais de 10 min) |
| Baixar só as compras que faltam               | `make compras` | retoma de onde parou |
| Atualizar a origem OLTP e o lago (lote e CDC)  | `make lago` | segundos |
| Demonstrar o CDC (altera, captura, desfaz)    | `make demo-cdc` | segundos |
| Rodar os testes Python                        | `make testes` | ~17 s, num Postgres descartável |
| Ver o estado dos serviços                     | `make status` | — |

No Windows, use os comandos `docker compose` da tabela seguinte.

**De onde vem o tempo da primeira carga** (medido em 24/11/2026, dados reais): CATMAT 18,5 min (694 páginas), embeddings do CATMAT ~36 min (250.915 textos na CPU), compras ~42 min (3.375 códigos), dbt e exportação ~1,5 min. O CATMAT e as compras agora baixam em paralelo (`CATMAT_PARALELISMO`, `COMPRAS_PARALELISMO`, padrão 4): na API real, 4,1× mais rápido no CATMAT e 3,0× nas compras, com conteúdo idêntico ao modo em sequência. O CATMAT em `raw` vale 30 dias (`CATMAT_VALIDADE_DIAS`; `--atualizar` força). Os embeddings são reaproveitados pelo hash: só a primeira carga paga as ~36 min.

| Para…                                           | Comando |
|-------------------------------------------------|---------|
| Subir tudo (reconstruindo o que mudou)          | `docker compose up --build` |
| Subir em segundo plano                          | `docker compose up --build -d` |
| Ver logs de um serviço                          | `docker compose logs -f ingest` |
| Reexecutar a carga e etapas seguintes           | `docker compose up --build ingest transformar semantica compras transformar_ouro` |
| Aplicar migrações novas                         | `docker compose run --rm migrate` |
| Recalcular só a busca semântica (incremental)   | `docker compose run --rm semantica` |
| Exportar a fila de revisão de candidatos CATMAT | `docker compose run --rm semantica python -m semantica fila` (gera `dados/semantica/fila_revisao.csv`) |
| Registrar a revisão de um candidato             | `docker compose run --rm semantica python -m semantica revisar --material ma0001 --codigo 123456 --decisao equivalente --revisor "Nome"` |
| Importar decisões revisadas numa planilha (CSV) | `docker compose run --rm semantica python -m semantica importar --arquivo ARQUIVO.csv --revisor "Nome"` (formato em [semantica.md](docs/dados-e-pipeline/semantica.md#8-decisões-em-lote-agentes-de-ia-e-planilhas)) |
| Medir a busca no conjunto de referência         | `docker compose run --rm semantica python -m semantica.medir_referencia` |
| Rebaixar e recarregar só as compras             | `docker compose up --build compras transformar_ouro` |
| Medições do ADR 0005 (exata x HNSW, vetores reais) | `docker compose run --rm semantica python medir_adr0005.py real` |
| Ler as mudanças da origem e gravar no lago      | `docker compose run --rm cdc` |
| Acompanhar as mudanças ao vivo                  | `docker compose run --rm cdc cdc --continuo 10` |
| Conferir o espelho do CDC com a origem          | `docker compose run --rm cdc conferir` |
| Regravar o lote de meses específicos            | `docker compose run --rm lote_aberto lote --meses 2022-08,2022-09` |
| Parar (mantém os dados do banco)                | `docker compose down` |
| **Apagar o banco e recomeçar do zero**          | `docker compose down -v` |

`down -v` apaga o volume do Postgres. Use-o para testar que a plataforma sobe do zero, como numa máquina limpa. O lago fica em `dados/lago/`, fora do volume: para recomeçar do zero de verdade, apague também essa pasta.

---

## Configuração

Todas as variáveis têm valor padrão, então **o `.env` é opcional**. Crie-o a partir de `.env.example` só para mudar algo:

| Variável            | Padrão  | Para que serve |
|---------------------|---------|----------------|
| `HOST_DO_BANCO` | `localhost` | Host para conexões iniciadas fora do Compose (dentro do Compose é `db`) |
| `PORTA_DO_BANCO` | `5432` | Porta publicada na sua máquina (dentro do Compose é sempre `5432`) |
| `NOME_DO_BANCO` | `sigma` | Nome do banco |
| `USUARIO_DO_BANCO` | `sigma` | Usuário |
| `SENHA_DO_BANCO` | `sigma` | Senha |
| `CATMAT_MAX_PAGINAS` | vazio (todas) | Limita as páginas do CATMAT baixadas pelo `ingest` (500 itens cada) |
| `CATMAT_PARALELISMO` | `4` | Páginas do CATMAT baixadas ao mesmo tempo (`1` = em sequência) |
| `CATMAT_VALIDADE_DIAS` | `30` | Idade máxima do CATMAT em `raw` antes de baixar de novo (`0` = nunca vence) |
| `COMPRAS_PARALELISMO` | `4` | Códigos de compras baixados ao mesmo tempo (`1` = em sequência; a API responde 429 se exagerar e o código recua) |
| `SEMANTICA_MODELO`  | `intfloat/multilingual-e5-small` | Modelo de embeddings (384 dimensões) |
| `SEMANTICA_TOP_K`   | `10`    | Candidatos CATMAT guardados por material |
| `SEMANTICA_LIMIAR`  | vazio   | Similaridade mínima para guardar um candidato (sem valor calibrado ainda) |
| `SEMANTICA_BUSCA_EXATA` | vazio | `1` = proíbe índice HNSW (hoje não há índice: a busca já é exata; ver ADR 0005) |

O Compose usa esses nomes em português para todos os serviços. `POSTGRES_DB`,
`POSTGRES_USER` e `POSTGRES_PASSWORD` aparecem apenas como nomes internos
exigidos pela imagem oficial do PostgreSQL; seus valores vêm das variáveis
portuguesas acima.

O `.env` está no `.gitignore` e não deve ser versionado.

---

## Estrutura do repositório

```
SIGMA-UnB/
├── docker-compose.yml          # sobe db, migrate, ingest, origem, lote_aberto, cdc, transformar, semantica, compras, transformar_ouro, exportar e painel
├── .env.example                # modelo de configuração
├── codigos/
│   ├── Dockerfile              # imagem Python usada pelas etapas ingest e dbt
│   ├── requirements.txt        # dependências Python
│   ├── normalizar.py           # funções de limpeza de texto e números
│   ├── medir_adr0001.py        # medições do ADR 0001
│   ├── medir_adr0005.py        # medições do ADR 0005 (busca exata x HNSW)
│   ├── semantica/              # busca semântica: normalização, embeddings, pgvector, busca híbrida, decisões
│   ├── inserir/                # download do estoque, do CATMAT e das compras públicas
│   ├── banco_de_dados/         # carga dos arquivos na camada raw
│   ├── oltp/                   # carga da origem transacional (OLTP) a partir de raw.estoque
│   ├── aberto/                 # lote e CDC da origem para o lago Delta (imagem própria)
│   └── validacao_e_cobertura_precos.py # exploração da API de preços públicos
├── db/
│   ├── Dockerfile              # postgres:16-alpine + pgvector
│   └── migrations/             # V1__descricao.sql, V2__..., aplicados em ordem pelo Flyway
├── docs/                       # site estático Docsify
│   ├── projeto/                # domínio, fontes, execução e glossário
│   ├── gestao/                 # backlog, diário e uso de IA
│   ├── adr/                    # decisões arquiteturais
│   ├── modelagem/              # diagramas, modelos e dicionário
│   ├── dados-e-pipeline/       # ingestão, camadas, consultas e validação
│   ├── testes/                 # testes de viabilidade
│   ├── assets/                 # imagens e diagramas
│   ├── home.md                 # página inicial do Docsify
│   ├── _sidebar.md             # navegação
│   └── index.html              # configuração do Docsify
├── modelagem/                  # diagrama ER, modelo relacional e fonte .drawio
├── AI-USAGE.md                 # aponta para docs/gestao/ai-usage.md
└── dados/                      # criado na execução; ignorado pelo git (lago/ é o lago Delta)
```

**Convenção das migrações:** `V<número>__<descrição>.sql` (dois sublinhados), por exemplo `V1__esquema_inicial.sql`. Uma migração já aplicada **nunca** é editada — qualquer mudança vira um arquivo novo com o próximo número.

---

## Problemas comuns

**Nada acontece / `error during connect` / `Cannot connect to the Docker daemon`**
O Docker não está rodando. No Windows, abra o Docker Desktop e espere *Engine running*. No Linux, `sudo systemctl start docker`.

**`port is already allocated` ou o `db` não fica pronto**
Já existe algo usando a porta 5432 (geralmente um Postgres instalado na máquina). Crie o `.env` e troque a porta, por exemplo `PORTA_DO_BANCO=5433`. Para descobrir quem ocupa a porta:

| Windows (PowerShell) | Linux |
|---|---|
| `netstat -ano \| findstr :5432` | `sudo ss -ltnp \| grep 5432` |

**`ingest` mostra falha ao baixar dados**
Confira a conexão com a internet e os logs do serviço: `docker compose logs ingest`. As respostas são gravadas diretamente nas tabelas `raw.estoque` e `raw.catmat`; não é necessário montar uma pasta local de dados.

**`ingest` sai com código diferente de zero**
Confira a mensagem do serviço `ingest`; a etapa seguinte (`transformar`) só é executada após a carga terminar com sucesso.

**`migrate` sai com erro de checksum**
Uma migração já aplicada foi editada. Desfaça a edição e crie uma migração nova — ou, só em desenvolvimento, recomece com `docker compose down -v`.

**Windows: erro de montagem de volume em `dados/`**
Confira em *Docker Desktop → Settings → Resources → File sharing* (ou na integração WSL) se a unidade onde está o repositório está compartilhada. Clonar dentro da sua pasta de usuário costuma evitar o problema.

**Mudei um arquivo Python e nada mudou**
Rode com `--build` para reconstruir a imagem: `docker compose up --build`.

---

## Estado atual

| Item | Situação |
|---|---|
| Banco PostgreSQL em Docker | ✅ |
| Migrações versionadas (Flyway) | ✅ V1–V14: esquema OLTP (V1), busca (V2–V6), checkpoints e cache (V7–V8), acesso e LGPD (V11–V13), publicação do CDC (V14) |
| Origem transacional (OLTP) populada | ✅ Serviço `origem`: `material`, `almoxarifado`, `estoque_saldo`, `carga_execucao` e `carga_rejeitado` |
| Ingestão em lote para formato aberto | ✅ Serviço `lote_aberto`: Delta Lake + Parquet ZSTD em `dados/lago/origem`, idempotente por mês ([ADR 0002](docs/adr/0002-mecanismo-de-ingestao-e-formato-aberto.md)) |
| Captura de mudanças (CDC) | ✅ Serviço `cdc`: decodificação lógica (`pgoutput`) → changelog e espelho em Delta; demonstração com `make demo-cdc` |
| Ingestão idempotente por hash em `raw.estoque` e `raw.catmat`, seguida da transformação dbt | ✅ |
| Download do estoque e do CATMAT, transformação dbt e candidatos semânticos | ✅ Integrados ao Compose |
| Camada ouro: fato com grão declarado, dimensões e SCD tipo 2 da correspondência (dbt snapshot) | ✅ [Camada ouro](docs/dados-e-pipeline/camada-ouro.md), [ADR 0007](docs/adr/0007-modelo-estrela-para-comparacao-de-precos.md) |
| Testes de volume, distribuição e domínio; freshness e SLA | ✅ `tests/`, `seeds/excecoes_qualidade.csv`, `dbt source freshness`, `ouro.monitor_atualizacao` |
| Consulta otimizada pelo plano de execução | ✅ [EXPLAIN (ANALYZE, BUFFERS) antes e depois](docs/dados-e-pipeline/consultas.md) |
| Orquestração agendada, retry e backfill | ✅ Dagster ([orquestração](docs/dados-e-pipeline/orquestracao.md)) |
| Painel analítico | ✅ Serviço `painel` (Streamlit, http://localhost:8501) |
| Compras públicas dos itens CATMAT aprovados (API Compras.gov.br) | ✅ Serviços `compras` e `transformar_ouro`: `raw.compras` → `bronze.compras` → `prata.compra_publica` |
| Coleta das APIs sem arquivos locais | ✅ Respostas gravadas diretamente em `raw`; checkpoint de consultas de compras no banco |
| ADRs ([`docs/adr/`](docs/adr/revisao-dos-gatilhos.md)) | ✅ 12 ADRs com opção nula, medição e gatilho; gatilhos revistos em 08/12/2026 |
| Diário ([`docs/gestao/diario/`](docs/gestao/diario/README.md)) | ✅ semanas 01 a 13 (07 a 13 reconstituídas) e retrospectiva |
| Registro de uso de IA ([`docs/gestao/ai-usage.md`](docs/gestao/ai-usage.md)) | ✅ |
| Cotações de lojas online | Fora da pergunta de gestão atual |
| Candidatos CATMAT por similaridade semântica (pgvector) | ✅ Execução real gerou 23.270 candidatos para 2.327 materiais; revisão e calibração do limiar pendentes ([documentação](docs/dados-e-pipeline/semantica.md)) |
