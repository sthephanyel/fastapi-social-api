import os

from slowapi import Limiter
from slowapi.util import get_remote_address

# Desligar só no teste de carga local (load/start_api.sh).
RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").lower() != "false"

# Contadores no Redis: um limite só, mesmo com vários processos da API.
limiter = Limiter(
    key_func=get_remote_address,
    enabled=RATE_LIMIT_ENABLED,
    storage_uri=os.getenv("REDIS_URL", "redis://localhost:6382/0"),
    storage_options={"socket_connect_timeout": 0.5, "socket_timeout": 0.5},
    # Redis fora: o login não para, e cada processo conta na própria memória.
    in_memory_fallback_enabled=True,
)
