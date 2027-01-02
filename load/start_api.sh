#!/usr/bin/env bash
# Sobe a API para o teste de carga: banco e Redis próprios, sem limite de requisições.
# Só para a máquina local. As variáveis abaixo têm prioridade sobre o .env.
set -euo pipefail
cd "$(dirname "$0")/.."

docker compose up -d --wait

exists=$(docker compose exec -T postgres psql -U social -d social -tAc "SELECT 1 FROM pg_database WHERE datname = 'social_load'")
if [ "$exists" != "1" ]; then
    docker compose exec -T postgres createdb -U social social_load
fi

export DATABASE_URL=postgresql://social:social@localhost:5436/social_load
export REDIS_URL=redis://localhost:6382/1
export COOKIE_SECURE=false
export RATE_LIMIT_ENABLED=false

# Cria ou atualiza as tabelas do banco de carga.
.venv/bin/alembic upgrade head

# Processos da API. Para comparar: WORKERS=4 ./load/start_api.sh
exec .venv/bin/uvicorn main:app --port 8000 --workers "${WORKERS:-1}"
