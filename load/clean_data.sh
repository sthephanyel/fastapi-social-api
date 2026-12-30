#!/usr/bin/env bash
# Apaga TODOS os dados gerados por testes: bancos social_load (carga) e social_test (unittest).
# Não tem como desfazer. O banco de desenvolvimento (social) não é tocado.
# Os nomes dos bancos são fixos de propósito. O Redis não precisa: as chaves expiram sozinhas.
set -euo pipefail
cd "$(dirname "$0")/.."

SQL="TRUNCATE logs, posts, sessions, users RESTART IDENTITY"
COUNT="SELECT current_database() AS banco, (SELECT count(*) FROM logs) AS logs, (SELECT count(*) FROM posts) AS posts, (SELECT count(*) FROM sessions) AS sessions, (SELECT count(*) FROM users) AS users;"

# Cada -c roda em sua própria transação (o VACUUM exige isso).
docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U social -d social_load -c "$SQL" -c "VACUUM" -c "$COUNT"
docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U social -d social_test -c "$SQL" -c "VACUUM" -c "$COUNT"
