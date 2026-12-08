-- V14: publicação para a captura de mudanças (CDC) da origem OLTP (ADR 0002).
--
-- O serviço `cdc` (python -m aberto cdc) lê, por decodificação lógica (plugin
-- pgoutput), as mudanças confirmadas nestas tabelas e as grava no lago em Delta.
-- O servidor precisa de wal_level=logical (ligado no serviço db do compose).
--
-- REPLICA IDENTITY FULL: UPDATE e DELETE trazem a linha antiga inteira, não só a
-- chave. O changelog guarda o "antes" de cada mudança (por exemplo, a descrição
-- antiga de um material renomeado), e reaplicar uma mudança converge para o mesmo
-- estado. Custo: o WAL de UPDATE/DELETE fica maior; as tabelas mudam pouco (carga
-- mensal), então o custo é desprezível.
--
-- O slot de replicação não é criado aqui: criar slot não pode acontecer numa
-- transação que já escreveu, e o Flyway roda cada migração numa transação. O próprio
-- serviço `cdc` cria o slot na primeira execução.

ALTER TABLE public.almoxarifado  REPLICA IDENTITY FULL;
ALTER TABLE public.material      REPLICA IDENTITY FULL;
ALTER TABLE public.estoque_saldo REPLICA IDENTITY FULL;

CREATE PUBLICATION sigma_cdc FOR TABLE public.almoxarifado, public.material, public.estoque_saldo;
