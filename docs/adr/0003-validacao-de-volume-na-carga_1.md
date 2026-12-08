# ADR 0003 — Queda de volume entre meses vira aviso, não recusa

| Campo | Valor |
|---|---|
| Status | Parcialmente substituído (09/11/2026): a regra hoje é o teste dbt `volume_estoque_mensal`, com exceções em semente (alternativa D) |
| Data | 19/10/2026 |
| Entrega | E1 / E2 |
| Autores | [nomes] |
| ADRs relacionados | [ADR 1](adr-1.md) |

## Contexto

O `carregar.py` tinha uma regra de segurança, a função `verificar_queda`. Para estoque e gastos, se um mês tivesse mais de 30% menos linhas que o mês anterior já carregado, o arquivo era **recusado**: a transação era desfeita e o `ingest` terminava com código 1. A intenção era impedir que um arquivo incompleto do portal entrasse no banco.

Na primeira carga completa (19/10/2026), a regra recusou **30 dos 40 meses de estoque**, de 11/2022 a 12/2025. Investigando:

- O estoque cai de 1.800 linhas (07/2022) para 830 (11/2022) e segue estável depois disso, descendo devagar até 680.
- Os 4 arquivos publicados para 11/2022 são cópias idênticas (mesmo md5). Não é um arquivo corrompido.
- A queda está concentrada no almoxarifado PRC (1.660 → 695). O Central quase não muda (140 → 135).
- Os 991 materiais que sumiram tinham saldo positivo, então não é apenas a omissão de itens zerados.
- Não existem arquivos de 08, 09 e 10/2022, e a mudança acontece dentro dessa lacuna.

Como a regra compara sempre com o último mês **aceito**, todos os meses seguintes eram comparados com as 1.800 linhas de 07/2022 e recusados em cadeia. O banco ficava sem estoque depois de 07/2022, justamente o período mais relevante para a pergunta de gestão.

## Alternativas consideradas

### A. Opção nula — manter a recusa

- **Prós:** protege contra arquivos truncados.
- **Contras:** uma mudança real na origem bloqueia permanentemente todos os meses seguintes. Hoje isso significa perder 30 de 40 meses de estoque.

### B. Desligar a verificação

- **Prós:** simples.
- **Contras:** perde o sinal de que algo mudou na origem; uma quebra como a de 11/2022 passaria despercebida.

### C. Manter a verificação, mas como aviso

- **Prós:** carrega o dado real, mantém o sinal visível no log e encadeia as comparações pelo mês realmente carregado, de modo que só o mês da quebra gera aviso.
- **Contras:** um arquivo realmente truncado também entraria no banco; a detecção passa a depender de alguém ler os avisos.

### D. Lista de exceções aprovadas (ex.: "estoque 11/2022 é quebra conhecida")

- **Prós:** mantém a recusa para casos novos.
- **Contras:** exige editar código ou configuração a cada mudança da origem; pouco ganho para o volume atual.

## Medição

| Situação | Meses de estoque no banco | Avisos | `ingest` |
|---|---:|---:|---|
| A — recusa (antes) | 10 (09/2020 a 07/2022) | — | código 1, 30 erros |
| C — aviso (depois) | 40 (09/2020 a 12/2025) | 1 (11/2022) | código 0 |

Verificação:

```sql
SELECT to_char(data_referencia,'YYYY-MM') mes, count(*)
FROM estoque_saldo GROUP BY 1 ORDER BY 1;
```

## Decisão

Adotamos a **alternativa C**. `verificar_queda` passa a devolver uma mensagem em vez de levantar `RuntimeError`, e `carregar_arquivo` imprime essa mensagem como `AVISO:` e grava o arquivo normalmente.

A quebra de 11/2022 fica registrada como **mudança de patamar na origem, de causa não identificada**, em [Caracterização da carga](../dados-e-pipeline/caracterizacao-da-carga.md#_5-qualidade-dos-dados).

## Consequências

- **Positivas:**
  - Os 40 meses de estoque ficam disponíveis.
  - O `ingest` volta a terminar com código 0.
  - A quebra continua visível no log.
- **Negativas:**
  - Um arquivo truncado pelo portal também seria aceito.
  - Comparações de **quantidade de itens** antes e depois de 11/2022 precisam de ressalva. Comparações de **preço**, que são o foco da pergunta de gestão, não são afetadas.
- **O que mudou no repositório:** `codigos/carregar.py` (`verificar_queda` e a chamada em `carregar_arquivo`).
- **Sugestão futura:** gravar o aviso em `carga_execucao` (exige uma nova migração), para que ele possa ser consultado no banco e não só no log.

## Gatilho de revisão

- A UnB explicar a quebra de 11/2022 (pedido via Fala.BR ou contato do dados.unb.br).
- Um novo aviso de queda aparecer em uma carga futura.
- Ser confirmado que o portal trunca arquivos (como parece acontecer com empenhos, sempre com 10.000 registros). Nesse caso, a recusa para arquivos suspeitos pode voltar a fazer sentido.

**Limiares (revisão de 08/12/2026):** reabrir se **mais de 1 mês por ano** precisar de exceção em `seeds/excecoes_qualidade.csv` para o teste de volume (hoje: 1 exceção, `PRC 2022-11`, em 39 meses), ou se um arquivo do estoque chegar com **exatamente o mesmo número de linhas em 3 meses seguidos** (sinal de truncamento, como nos empenhos).

## Revisão de 08/12/2026: o que mudou depois desta decisão

O `codigos/carregar.py` foi removido em 09/11/2026, quando a ingestão passou a gravar direto na `raw` ([ADR 0009](adr/0009-ingestao-direta-na-raw.md)). A verificação de volume foi para o dbt como teste de dados (`tests/volume_estoque_mensal.sql`):

- a regra é a mesma (variação de mais de 30% entre meses publicados), mas agora **por almoxarifado** e comparando com o mês publicado anterior, e não com o último aceito, o que evita a recusa em cadeia que motivou este ADR;
- uma variação nova **derruba o build** (volta a ser recusa), a menos que esteja em `seeds/excecoes_qualidade.csv` com o motivo e a data. Na prática, foi adotada a alternativa D, descartada acima.

**Por que a mudança é aceitável:** o que tornava a recusa inviável era o efeito em cadeia, e ele não existe mais, porque cada mês é comparado com o anterior publicado. A exceção explícita registra a decisão de aceitar uma quebra, com o motivo, em vez de depender de alguém ler um aviso no log, que era a principal desvantagem da alternativa C.

A Squad precisa confirmar esta revisão. Se confirmada, o status passa a "Substituído pelo teste `volume_estoque_mensal` (alternativa D)".

O gatilho "A UnB explicar a quebra de 11/2022" continua aberto: não há registro de pedido via Fala.BR.
