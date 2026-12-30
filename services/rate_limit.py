import os

from slowapi import Limiter
from slowapi.util import get_remote_address

# Desligar só no teste de carga local (load/start_api.sh).
RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").lower() != "false"

# Contadores em memória: valem por processo. Trocar por Redis é um dos próximos passos.
limiter = Limiter(key_func=get_remote_address, enabled=RATE_LIMIT_ENABLED)
