-- Limpeza periódica (para agendar, por exemplo, uma vez por dia). Pode ser repetida.
-- O Redis não precisa: as chaves expiram sozinhas.
BEGIN;

-- Sessão expirada já é recusada, revogada ou não.
DELETE FROM sessions WHERE expires_at < now();

-- Histórico de requisições: mantém os últimos 90 dias (os logs guardam IP).
DELETE FROM logs WHERE created_at < now() - interval '90 days';

COMMIT;
