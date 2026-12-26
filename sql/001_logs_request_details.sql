-- Bancos criados antes destas colunas (create_all não altera tabela existente).
ALTER TABLE IF EXISTS logs
    ADD COLUMN IF NOT EXISTS query_params JSON,
    ADD COLUMN IF NOT EXISTS path_params JSON,
    ADD COLUMN IF NOT EXISTS body JSON,
    ADD COLUMN IF NOT EXISTS ip VARCHAR,
    ADD COLUMN IF NOT EXISTS error VARCHAR;
CREATE INDEX IF NOT EXISTS ix_logs_ip ON logs (ip);
