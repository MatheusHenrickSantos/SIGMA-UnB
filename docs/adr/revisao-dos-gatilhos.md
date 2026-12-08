# Revisão do portfólio de ADRs e dos gatilhos de revisão (E4)

Releitura de todos os ADRs em 24/11/2026: cada um tem a opção nula, uma medição e um gatilho? Algum gatilho já disparou? Se disparou e a decisão não foi revista, está registrado abaixo.

## Portfólio

| ADR | Decisão | Status | Opção nula | Medição | Gatilho com número | Situação |
|---|---|---|:-:|:-:|:-:|---|
| [1](adr/adr-1.md) | Modelo *current-state* com snapshots append-only | aceito | sim | sim | sim (limiares em 08/12) | Snapshots realizados no lago Delta (lote) e no changelog do CDC, na `main` desde 08/12 |
| [0002](adr/0002-mecanismo-de-ingestao-e-formato-aberto.md) | Lote e CDC da origem OLTP para Delta Lake (Parquet ZSTD) | aceito (08/12) | sim | sim | sim | Preenchido em 08/12 junto com a implementação na `main` (serviços `origem`, `lote_aberto`, `cdc`; V14). A `e2-entrega` não existe mais no remoto |
| [0003](adr/0003-validacao-de-volume-na-carga_1.md) | Queda de volume vira aviso | parcialmente substituído | sim | sim | sim (08/12) | Revisão de 08/12 registra a troca pelo teste dbt `volume_estoque_mensal` com exceções em semente; falta a Squad confirmar |
| [0004](adr/0004-adotar-dados-de-estoque-e-precos-publicos.md) | Estoque + preços públicos como foco | aceito | sim | sim | sim (50%) | Dois dos três gatilhos estão disparados ou indeterminados (abaixo) |
| [0005](adr/0005-busca-semantica-com-pgvector.md) | Busca por embeddings no pgvector, exata | aceito (08/12) | sim | sim (vetores reais em 24/11) | sim | Medição com vetores reais feita em 24/11 (seção no ADR); gatilho 3 disparou e gerou o 0006 |
| [0006](adr/0006-busca-hibrida-e-decisoes-por-agentes.md) | Busca híbrida e decisões por agentes | aceito (08/12) | sim | sim | sim | Gatilho 1 abaixo do limiar; gatilho 2 sem como avaliar; plano de mitigação registrado em 08/12 |
| [0007](adr/0007-modelo-estrela-para-comparacao-de-precos.md) | Modelo estrela, grão mensal, dbt + Dagster | aceito (08/12) | sim | tabela de grão (sem seção própria) | sim | Tensão com a minimização do fornecedor (0012) resolvida em 08/12: grão mensal mantido, referência por mediana sem fornecedor |
| [0008](adr/0008-correspondencia-na-prata-e-busca-tecnica.md) | Correspondência na prata; schema `busca` | aceito | sim (08/12) | sim (08/12) | sim (08/12) | Completado em 08/12 com números da carga de 10/11 |
| [0009](adr/0009-ingestao-direta-na-raw.md) | Gravar as APIs direto na raw | aceito | sim (08/12) | sim (08/12) | sim (08/12) | Completado em 08/12 com números da carga de 10/11 |
| [0010](adr/0010-camada-semantica-de-metricas-em-macros-dbt.md) | Métricas em macros dbt | aceito (08/12) | sim | sim | sim | Novo (E4) |
| [0011](adr/0011-etl-reverso-por-arquivo-e-tabela-com-destino-que-puxa.md) | ETL reverso por arquivo e tabela, destino puxa | aceito (08/12) | sim (CSV) | sim | sim | Novo (E4) |
| [0012](adr/0012-governanca-lgpd-e-controle-de-acesso.md) | Minimização e controle de acesso por papéis | aceito (08/12) | sim | sim | sim | Novo (E4) |

**Atualização de 08/12/2026:** os ADRs 0002, 0005, 0006, 0007, 0010, 0011 e 0012 passaram a **aceito**. Na redação original de 24/11, quatro dos sete ADRs da `main` (0005, 0006, 0007 e os novos) estavam propostos. Um ADR proposto que sustenta o pipeline em produção local é decisão tomada sem revisão: item de retrospectiva.

## Gatilhos que dispararam (ou não podem ser avaliados)

| ADR | Gatilho | Estado | Evidência | O que fazer |
|---|---|---|---|---|
| 0003 | A UnB explicar a quebra de 11/2022 | **Aberto desde 10/11** | Nenhuma resposta registrada; a série tem ainda 16 de 55 meses sem arquivo | Pedir via Fala.BR; manter a exceção `PRC 2022-11` na semente |
| 0003 | (implícito) a decisão "aviso, não recusa" deixou de valer | **Registrada em 08/12** | `carregar.py` saiu em 09/11; `tests/volume_estoque_mensal.sql` faz o build falhar a menos que a ocorrência esteja em `seeds/excecoes_qualidade.csv`: voltou a ser recusa com lista de exceções | Feito: 0003 com status "parcialmente substituído" e seção de revisão; falta a Squad confirmar |
| 0004 | Menos de 50% dos materiais com correspondência **revisada** e preço público | **Indeterminado; escopo mantido em 08/12** | 0 de 2.306 correspondências revisadas por pessoa; só por agente, 1.255 de 2.306 (54%) têm preço público (carga de 10/11) | Definir "revisada" (pessoa?) e conferir uma amostra |
| 0004 | Dados não permitem verificar unidade ou período em mais da metade dos preços | **Disparado para a unidade; escopo mantido em 08/12** | O estoque não informa unidade de fornecimento (100% das linhas); o teste `distribuicao_preco_compra_publica` já registrava 5,86% de compras a mais de 10× da mediana por unidades diferentes (carga de 10/11); `qualidade_dados` passa a medir a divergência de unidade com a carga real; o painel avisa a limitação | Registrar no escopo que a comparação é um sinal; avaliar conversão de unidade (ADR 0011, gatilho) |
| 0005 | Medição com vetores reais | **Feita em 24/11** | Seção *Medição com vetores reais* do ADR | Revisão da Squad para mudar o status |
| 0005 | Menos de 70% com item equivalente entre os candidatos | **Disparou para o cosseno puro (69,9%) e gerou o 0006** | 0006 mede 88,3% recuperados na busca híbrida | É o exemplo de gatilho que funcionou |
| 0006 | Top-1 híbrido abaixo de 70% depois da revisão humana | **Abaixo (59,2%)**, mas o conjunto de referência é rotulado por IA; plano de mitigação em 08/12 | Não existe referência corrigida por pessoa | Testar o cross-encoder (alternativa C) ou rotular uma amostra por pessoas |
| 0006 | Conferência humana altera mais de 20% das decisões de confiança baixa | **Não avaliável** | 0% conferido por pessoa | Priorizar a [fila de conferência](dados-e-pipeline/consumo-e-etl-reverso.md) por valor × confiança |
| 0006 | Menos da metade do valor do estoque com preço público | **Por 0,9 ponto não disparou** (50,9%) | `qualidade_dados` marca `comparacao_valor_comparavel_pct` em *atenção* (limite 60) | Ampliar a janela de compras e medir de novo |
| 0007 | Grão mensal insuficiente se a pergunta exigir fornecedor | **Resolvido em 08/12** (grão mantido) | O backlog original (RF-03) pergunta por fornecedores; o 0012 remove o fornecedor da raw | Decidir com a Squad: reter só CNPJ de pessoa jurídica com acesso restrito (gatilho do 0012) |

## Lacunas do portfólio

Situação em 08/12/2026:

- ~~**ADR 0002**: preencher ou marcar como substituído~~. Preenchido com a decisão implementada (lote e CDC para Delta Lake).
- ~~**ADRs 0008 e 0009**: faltam opção nula, medição e gatilho~~. Completados com os números da carga de 10/11.
- ~~**Gatilhos sem número** (ADR 1, ADR 0003)~~. Limiares acrescentados.
- ~~**Status "proposto"** em 0002, 0005, 0006, 0007, 0010, 0011 e 0012~~. Aceitos em 08/12.
- ~~**Gatilhos disparados sem decisão registrada**~~. Decisões registradas em 08/12: 0004 mantém o escopo para a E4, com o resultado apresentado como sinal; 0006 mantém o método com plano de mitigação (conferência humana antes de trocar a reordenação); 0007 mantém o grão mensal sem o fornecedor.

## Como manter

A cada Entrega: reler este quadro, medir os números que os gatilhos citam (todos têm consulta ou script) e anotar aqui o que disparou. Os números do painel de qualidade (`ouro.qualidade_dados`) já cobrem boa parte: frescor, cobertura, unidade, correspondência conferida.
