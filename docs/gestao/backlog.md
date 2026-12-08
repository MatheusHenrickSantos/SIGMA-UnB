# Backlog do produto

Requisitos do SIGMA-UnB: o que esperamos ter construído no fim da disciplina. A coluna **Etapa** indica a Entrega em que cada item deve ficar pronto; os itens já entregues estão marcados.

**Situação revista em 08/12/2026** contra o repositório. Depois da mudança de tema ([ADR 0004](adr/0004-adotar-dados-de-estoque-e-precos-publicos.md)), os itens sobre empenhos, fornecedores, unidades e lojas online saíram do escopo e estão marcados como ✖.

**Prioridade (MoSCoW):** **Must** = exigido pelo checklist de aceite da Entrega ou necessário para responder à pergunta de gestão · **Should** = importante, entra se o prazo permitir · **Could** = desejável · **Won't** = fora do escopo, de propósito.

**Situação:** ✅ pronto · 🚧 parcial · ⏳ não iniciado · ✖ fora do escopo atual

---

## Visão

O SIGMA-UnB mostra os materiais disponíveis no almoxarifado da UnB e monitora seus preços em lojas online ao longo do tempo, para evitar compras acima do preço de mercado e facilitar o acompanhamento de disponibilidade e custo.

**Usuários:** gestores da UnB, chefes de departamento e Centro Acadêmico.

**Pergunta de gestão** (a mesma do README e da [página inicial](home.md), desde o ADR 0004):

> Para quais materiais do estoque da UnB é possível encontrar um item correspondente no CATMAT e em compras públicas comparáveis, e quais apresentam as maiores diferenças entre o preço registrado no estoque e os preços dessas compras, por almoxarifado e período?

A pergunta anterior (alta de preço e concentração de fornecedores nos empenhos) foi substituída. A comparação com lojas online saiu do escopo: a referência de preço passou a ser a compra pública.

## Etapas

| Etapa | Tema | Prazo | Peso | Estado |
|---|---|---|---|---|
| E1 | Modelagem e carga da origem (OLTP) | 22/09/2026 | 10% | ✅ tag `e1` |
| E2 | Ingestão em lote e captura de mudanças | 13/10/2026 | 12% | 🚧 tag `e2` sem CDC nem formato aberto; os dois só entraram na `main` em 08/12 |
| E3 | Camada analítica transformada, testada e orquestrada | 03/11/2026 | 14% | ✅ tag `e3` (10/11) |
| E4 | Plataforma completa, governada e defendida | 24/11/2026 | 14% | 🚧 entregue na `main` (24–25/11); pendências fechadas em 08/12; falta a tag `e4` |

---

## Requisitos funcionais

Cada item é uma história: **como** [usuário], **quero** [capacidade], **para** [benefício].

### Preço e gasto (o núcleo da pergunta de gestão)

| ID | História | Prio | Etapa | Situação |
|---|---|---|---|---|
| RF-00 | Como equipe, quero a mesma pergunta de gestão no README e na página inicial, para que o escopo, o painel e as métricas respondam a ela.. | Must | E2 | ✅ README, página inicial e backlog com a mesma pergunta |
| RF-01 | Como gestor, quero ver a evolução do preço unitário de cada material ao longo do tempo, para identificar os que subiram mais rápido. | Must | E3 | ✅ aba *Buscar produto* do painel: preço unitário mês a mês por almoxarifado |
| RF-02 | Como gestor, quero um ranking dos materiais com maior alta de preço no período, para priorizar a revisão de compras. | Must | E3 | 🚧 ranking por diferença em relação à compra pública (aba *Maiores diferenças*); ranking por alta no tempo não existe |
| RF-03 | Como gestor, quero ver quais fornecedores (credores) concentraram os empenhos de cada material, para avaliar dependência e concorrência. | Must | E3 | ✖ fornecedor removido da raw ([ADR 0012](adr/0012-governanca-lgpd-e-controle-de-acesso.md)); tensão registrada no ADR 0007 |
| RF-04 | Como gestor, quero comparar o preço unitário registrado no almoxarifado com o preço de mercado em lojas online, para identificar compras acima do mercado. Complemento da pergunta base. | Should | E3 | ✅ com compras públicas no lugar de lojas online (`ouro.fato_comparacao_preco`) |
| RF-05 | Como gestor, quero estimar quanto a UnB gastaria a menos se tivesse pago o preço de mercado, para dimensionar a economia possível. | Could | E3 | ✅ métrica `economia_potencial` ([ADR 0010](adr/0010-camada-semantica-de-metricas-em-macros-dbt.md)) |
| RF-06 | Como chefe de departamento, quero filtrar os gastos e as requisições por unidade, período e natureza da despesa, para acompanhar meu departamento. | Should | E3 | ✖ gastos e requisições saíram do escopo (ADR 0004) |

### Estoque e disponibilidade

| ID | História | Prio | Etapa | Situação |
|---|---|---|---|---|
| RF-07 | Como gestor, quero consultar o saldo atual de cada material por almoxarifado, para saber o que está disponível. | Must | E3 | ✅ abas *Almoxarifados* e *Buscar produto* |
| RF-08 | Como gestor, quero ver o valor imobilizado em estoque por material e por almoxarifado, para identificar o capital parado. | Should | E3 | ✅ métrica `valor_estoque` e aba *Almoxarifados* |
| RF-09 | Como gestor, quero ver o histórico do saldo de um material mês a mês, para entender o consumo. | Should | E3 | ✅ tabela mês a mês na aba *Buscar produto* |
| RF-10 | Como Centro Acadêmico, quero ver a demanda e os gastos por unidade acadêmica, para acompanhar como a universidade usa os recursos. | Could | E3 | ✖ saiu do escopo (ADR 0004) |

### Preços de mercado

| ID | História | Prio | Etapa | Situação |
|---|---|---|---|---|
| RF-11 | Como sistema, quero coletar toda semana o preço de cada material em lojas online, para ter uma série de preços de mercado. | Should | E2 | ✖ substituída pelas compras públicas (Mercado Livre exigia token; ADR 0004) |
| RF-12 | Como sistema, quero ligar cada material do almoxarifado a uma busca confiável (`termo_busca`), para que a cotação seja do produto certo. | Should | E2 | ✅ substituída pela correspondência material × CATMAT ([ADR 0005](adr/0005-busca-semantica-com-pgvector.md), [0006](adr/0006-busca-hibrida-e-decisoes-por-agentes.md)); 0 conferidas por pessoa |
| RF-13 | Como gestor, quero que cotações atípicas (outliers, produto errado) sejam sinalizadas ou descartadas, para que a comparação de preço seja confiável. | Should | E3 | 🚧 testes `distribuicao_preco_compra_publica` e `distribuicao_salto_preco_estoque`, exceções em semente; divergência de unidade só sinalizada |

### Consumo e devolução ao operacional (E4)

| ID | História | Prio | Etapa | Situação |
|---|---|---|---|---|
| RF-14 | Como gestor, quero um painel analítico que responda diretamente à pergunta de gestão, sem gráficos que não ajudam a decidir. | Must | E3 | ✅ serviço `painel` (Streamlit), 7 abas |
| RF-15 | Como gestor, quero que cada métrica (por exemplo, variação de preço e economia potencial) tenha uma definição única e versionada, para que duas telas nunca mostrem valores diferentes. | Must | E4 | ✅ `macros/metricas.sql`, `ouro.metrica_mensal` (ADR 0010) |
| RF-16 | Como setor de compras ou almoxarifado, quero receber a lista de materiais com preço acima do mercado em um sistema onde eu aja (tabela lida por uma aplicação, arquivo ou API), para renegociar ou rever a próxima compra. | Must | E4 | 🚧 CSV e tabela com RLS (ADR 0011); falta evidência de uso pelo setor de compras |
| RF-17 | Como gestor, quero exportar os resultados (CSV ou PDF), para levar a análise a reuniões. | Could | E4 | 🚧 CSV de alertas em `dados/saida`; o painel não tem botão de exportar |

---

## Requisitos de dados e plataforma

### Origem e ingestão (E1 e E2)

| ID | Requisito | Prio | Etapa | Situação |
|---|---|---|---|---|
| RD-01 | Ingerir os cinco datasets do portal dados.unb.br de forma automatizada, com manifesto (url, data, sha256). | Must | E1 | ✅ hoje: estoque (dados.unb.br), CATMAT e compras (Compras.gov.br), direto na raw com hash ([ADR 0009](adr/0009-ingestao-direta-na-raw.md)) |
| RD-02 | Carregar os dados em um banco transacional PostgreSQL com esquema versionado (Flyway), integridade referencial e registro de rejeitados. | Must | E1 | ✅ |
| RD-03 | A carga completa deve funcionar: todos os meses de estoque carregados (hoje 30 meses são rejeitados pela trava de queda de 30%). | Must | E2 | ✅ 39 meses; queda de 11/2022 como exceção registrada (ADR 0003) |
| RD-04 | Ingestão em lote idempotente e reexecutável, sem duplicar linhas. | Must | E2 | ✅ raw por hash; origem por sha256; lote Delta por mês ([ADR 0002](adr/0002-mecanismo-de-ingestao-e-formato-aberto.md)) |
| RD-05 | Captura de mudanças do OLTP (CDC por decodificação lógica ou fluxo equivalente), entregue a jusante, com script que altera linhas e mostra o efeito. | Must | E2 | ✅ desde 08/12: slot de replicação lógica (`pgoutput`), serviço `cdc`, `make demo-cdc` |
| RD-06 | Camada analítica em formato aberto: Parquet, com tabela Iceberg ou Delta por cima. | Must | E2 | ✅ desde 08/12: Delta Lake em `dados/lago/` |
| RD-07 | Parquet particionado e compactado, com serialização e compressão justificadas pelo padrão de acesso. | Must | E2 | ✅ partição por ano, ZSTD nível 3, medido contra Snappy e CSV (ADR 0002) |
| RD-08 | Semântica de entrega declarada e demonstrada (reprocessar não muda o resultado). | Must | E2 | ✅ lote idempotente por mês; CDC pelo menos uma vez + MERGE = efetivamente uma vez (teste com queda simulada) |
| RD-09 | Tratamento explícito de dado atrasado e de reprocessamento de janela. | Must | E2 | ✅ impressão digital por mês: mês atrasado ou republicado é gravado sem janela fixa |
| RD-10 | Histórico de cargas: snapshots append-only do estoque, para comparar versões (ADR 1). | Should | E2 | ✅ versões Delta do lote e changelog do CDC com antes e depois |

### Modelagem, transformação e orquestração (E3)

| ID | Requisito | Prio | Etapa | Situação |
|---|---|---|---|---|
| RD-11 | Modelo dimensional com fato e dimensão, **granularidade declarada por extenso** em cada fato (por exemplo, "uma linha por material por almoxarifado por mês"). | Must | E3 | ✅ `fato_comparacao_preco`: material × almoxarifado × mês ([ADR 0007](adr/0007-modelo-estrela-para-comparacao-de-precos.md)) |
| RD-12 | Ao menos uma dimensão de variação lenta com histórico preservado (tipo 2), e não sobrescrita. Candidatas: unidade (nome, sigla e hierarquia mudam) e credor (razão social). | Must | E3 | ✅ snapshot SCD 2 da correspondência (`snapshots/snap_correspondencia_material.sql`) |
| RD-13 | Transformações em ferramenta declarativa e versionada (dbt ou SQLMesh), organizadas em camadas (por exemplo, *staging*, intermediária e *marts*). | Must | E3 | ✅ dbt: bronze, prata, ouro, reverso |
| RD-14 | Testes de dados: esquema, volume, unicidade, integridade referencial e ao menos um de distribuição. Os testes devem pegar sujeira real do domínio (valor negativo, salto de série, material que some entre dois meses), não só `not_null` em coluna que nunca é nula. | Must | E3 | ✅ `tests/` (volume, distribuição, salto de série, material que some e volta) |
| RD-15 | Orquestração agendada, com grafo de dependência e retry exercitado (derrubar uma dependência de propósito e mostrar o resultado). | Must | E3 | ✅ Dagster com RetryPolicy; `orquestracao/demonstrar_retry.sh` |
| RD-16 | Backfill executado de verdade e demonstrável. | Must | E3 | ✅ job `recarga_mensal` particionado por mês ([orquestração](dados-e-pipeline/orquestracao.md)) |
| RD-17 | Ao menos uma consulta otimizada a partir do plano de execução, com `EXPLAIN (ANALYZE, BUFFERS)` antes e depois no repositório. | Must | E3 | ✅ [consultas](dados-e-pipeline/consultas.md) e `docs/dados-e-pipeline/planos/` |
| RD-18 | Métrica de freshness e SLA declarado para ao menos uma tabela de consumo. | Must | E3 | ✅ `dbt source freshness` e `ouro.monitor_atualizacao` (SLA de 45 dias) |
| RD-19 | A coleta semanal de preços de mercado roda agendada dentro da mesma orquestração. | Should | E3 | ✖ coleta de lojas online saiu do escopo; compras e CDC estão agendados no Dagster |
| RD-20 | Consultas analíticas de até 2 segundos para uso interativo (meta do ADR 1). | Should | E3 | 🚧 a meta de 2 s não tem medição consolidada para as consultas do painel |

### Disponibilização e governança (E4)

| ID | Requisito | Prio | Etapa | Situação |
|---|---|---|---|---|
| RD-21 | Camada semântica de métricas (métricas do dbt ou equivalente), com a definição de cada métrica versionada num único lugar; painel e ETL reverso leem a mesma definição. | Must | E4 | ✅ ADR 0010; painel, qualidade e ETL reverso leem a mesma definição (teste `consistencia_metricas_e_alertas`) |
| RD-22 | ETL reverso: ao menos uma métrica tratada volta a um sistema operacional, com consumidor e uso declarados, e com política para o destino fora do ar (empurra ou puxa, e com que frequência). | Must | E4 | ✅ ADR 0011 (o destino puxa; CSV + tabela) |
| RD-23 | Catálogo de dados publicado. | Must | E4 | ✅ [catálogo gerado](governanca/catalogo-gerado.md) |
| RD-24 | Linhagem da fonte ao consumo: de uma coluna do painel até a fonte pública, passando pelo OLTP e pelas camadas analíticas. | Must | E4 | ✅ [catálogo e linhagem](governanca/catalogo-e-linhagem.md) |
| RD-25 | Análise de LGPD: cada dado pessoal identificado (credores pessoa física, requisições de serviço), a base legal, o prazo de retenção e o mecanismo de descarte; incluir o risco de reidentificação por cruzamento de bases. | Must | E4 | ✅ [LGPD](governanca/lgpd.md), V12; não é parecer jurídico |
| RD-26 | Controle de acesso demonstrado em ao menos um recorte de linha ou de coluna, com privilégio mínimo (por exemplo, papéis no banco e mascaramento do nome do credor). | Must | E4 | ✅ V11 e V13, RLS e permissão por coluna ([acesso](governanca/acesso.md)) |

---

## Requisitos não funcionais e de processo

| ID | Requisito | Prio | Etapa | Situação |
|---|---|---|---|---|
| RNF-01 | Tudo sobe do zero com um único `docker compose up --build`, em Windows e Linux. | Must | todas | 🚧 não testado do zero depois das mudanças de 08/12 |
| RNF-02 | Reprodutibilidade: outra pessoa clona o repositório e obtém o mesmo resultado, com instruções no README. | Must | todas | 🚧 idem: rodar `git clone` + `docker compose up --build` num diretório novo |
| RNF-03 | Cada Entrega marcada com uma tag no repositório público (`e2`, `e3`, `e4`). | Must | todas | 🚧 tags `e1`, `e2`, `e3`; falta `e4` |
| RNF-04 | Portfólio completo de 5 ADRs, cada um com a opção nula considerada, uma medição e gatilhos de revisão; reler os anteriores a cada Entrega para ver se algum gatilho disparou. | Must | E4 | ✅ 12 ADRs com opção nula, medição e gatilho; aceitos (0003 parcialmente substituído); gatilhos revistos em 08/12 ([revisão dos gatilhos](adr/revisao-dos-gatilhos.md)) |
| RNF-05 | Diário de bordo semanal e registro de uso de IA mantidos durante o trabalho, com retrospectiva do ciclo no fim. | Must | todas | 🚧 diário das semanas 07 a 13 reconstituído do git em 08/12; retrospectiva é rascunho |
| RNF-06 | Documentação publicada (Docsify), com diagramas de arquitetura, modelo e dicionário de dados. | Must | todas | ✅ |
| RNF-07 | Defesa de 20 minutos com arguição, que sirva ao público técnico (como a métrica é calculada e por que naquela granularidade) e ao de gestão (o que a plataforma permite decidir que antes não se decidia). | Must | E4 | ⏳ sem registro da defesa no repositório |
| RNF-08 | Carga mensal em até 5 minutos (meta do ADR 1). | Should | E3 | 🚧 primeira carga ~32 min (busca semântica); a carga mensal incremental não foi medida |
| RNF-09 | Custo de armazenamento controlado, com política de retenção dos snapshots. | Should | E3 | 🚧 lago com VACUUM de 7 dias (`python -m aberto manutencao`); sem política para o PostgreSQL |
| RNF-10 | O dado não fica refém do motor: qualquer leitor compatível consegue ler a camada analítica. | Must | E2 | ✅ Delta/Parquet; `python -m aberto ler` lê só com pyarrow |

---

## Decisões (ADRs)

O portfólio tem 12 ADRs (o enunciado pede pelo menos 5). Situação de cada um em [Revisão dos gatilhos](adr/revisao-dos-gatilhos.md).

| ADR | Etapa | Tema | Status |
|---|---|---|---|
| [1](adr/adr-1.md) | E1 | Modelo *current-state* com snapshots append-only | aceito |
| [0002](adr/0002-mecanismo-de-ingestao-e-formato-aberto.md) | E2 | Lote e CDC da origem para Delta Lake | aceito |
| [0003](adr/0003-validacao-de-volume-na-carga_1.md) | E2 | Validação de volume | parcialmente substituído |
| [0004](adr/0004-adotar-dados-de-estoque-e-precos-publicos.md) | E3 | Estoque + preços públicos | aceito |
| [0005](adr/0005-busca-semantica-com-pgvector.md) | E3 | Busca semântica com pgvector | aceito |
| [0006](adr/0006-busca-hibrida-e-decisoes-por-agentes.md) | E3 | Busca híbrida e decisões por agentes | aceito |
| [0007](adr/0007-modelo-estrela-para-comparacao-de-precos.md) | E3 | Modelo estrela, dbt e Dagster | aceito |
| [0008](adr/0008-correspondencia-na-prata-e-busca-tecnica.md) | E4 | Correspondência na prata; schema `busca` | aceito |
| [0009](adr/0009-ingestao-direta-na-raw.md) | E4 | APIs direto na raw | aceito |
| [0010](adr/0010-camada-semantica-de-metricas-em-macros-dbt.md) | E4 | Métricas em macros dbt | aceito |
| [0011](adr/0011-etl-reverso-por-arquivo-e-tabela-com-destino-que-puxa.md) | E4 | ETL reverso, destino puxa | aceito |
| [0012](adr/0012-governanca-lgpd-e-controle-de-acesso.md) | E4 | LGPD e controle de acesso | aceito |

## Fora do escopo (Won't)

- Tempo real estrito: a fonte é publicada em lote mensal, e o ADR 1 aceita processamento programado.
- Alterar os dados da UnB: o sistema só lê o portal público.
- Previsão de preços ou recomendação automática de compra.
- Login por usuário na interface do painel; o controle de acesso exigido é no nível do banco (RD-26).
- Segundo painel em Phoenix/Elixir (branch `dashboard`, Israel, 23 a 26/11). **Descartado da `main` em 08/12/2026**, pelos motivos abaixo. A branch fica no remoto como referência:
  - a migração `V11__remover_esquema_origem_obsoleto.sql` colide com a `V11__papeis_de_acesso.sql` da `main`, e o Flyway recusaria as duas com o mesmo número;
  - essa migração apaga as tabelas da origem OLTP (`material`, `almoxarifado`, `estoque_saldo` e as outras da V1), que são a fonte do lote e do CDC ([ADR 0002](adr/0002-mecanismo-de-ingestao-e-formato-aberto.md)) e um requisito obrigatório da disciplina;
  - o serviço `painel_sigma` conecta como o dono do banco (`sigma`), e não como `sigma_painel_app` (V13, só leitura da ouro). Também publica a porta 4000 em todas as interfaces, ao contrário da regra do loopback, e cria tabelas próprias (Lotus) por migrações Ecto, fora do Flyway;
  - o compose da branch exige `PAINEL_SIGMA_CHAVE_SECRETA`, o que quebra a subida sem `.env` (RNF-01);
  - o painel Streamlit já cobre o RF-14.

## Pontos em aberto

Situação em 08/12/2026:

- Testar a subida do zero num clone limpo e criar a tag `e4`.
- Conferir por pessoas uma amostra das correspondências CATMAT, por valor × confiança (passos 1 e 2 do plano do [ADR 0006](adr/0006-busca-hibrida-e-decisoes-por-agentes.md)).
- Obter do setor de compras um retorno sobre os alertas do ETL reverso.
