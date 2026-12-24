from slowapi import Limiter
from slowapi.util import get_remote_address

# Contadores em memória: valem por processo. Trocar por Redis é um dos próximos passos.
limiter = Limiter(key_func=get_remote_address)
