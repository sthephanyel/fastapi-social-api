import json
import logging
import os
from decimal import Decimal
from typing import Optional

import redis

logger = logging.getLogger(__name__)


def _json_default(obj):
    if isinstance(obj, Decimal):
        return float(obj)
    return str(obj)

redis_client = redis.from_url(
    os.getenv("REDIS_URL", "redis://localhost:6382/0"),
    decode_responses=True,
    # Redis travado não pode travar a requisição: estoura o tempo e cai no banco.
    socket_connect_timeout=0.5,
    socket_timeout=0.5,
)


def get_cache(key: str) -> Optional[dict]:
    try:
        value = redis_client.get(key)
    except redis.RedisError:
        logger.exception("Falha ao ler cache (key=%s)", key)
        return None

    if value is None:
        return None

    return json.loads(value)


def set_cache(key: str, value: dict, ttl: int = 300, only_if_missing: bool = False, required: bool = False):
    """`required=True` propaga a falha, para quem não pode seguir sem a gravação."""
    try:
        redis_client.set(key, json.dumps(value, default=_json_default), ex=ttl, nx=only_if_missing)
    except redis.RedisError:
        logger.exception("Falha ao gravar cache (key=%s)", key)
        if required:
            raise


def delete_cache(key: str):
    try:
        redis_client.delete(key)
    except redis.RedisError:
        logger.exception("Falha ao apagar cache (key=%s)", key)


def get_version(key: str) -> Optional[int]:
    """Versão atual de um grupo de chaves. None = Redis indisponível, não use o cache."""
    try:
        return int(redis_client.get(key) or 0)
    except redis.RedisError:
        logger.exception("Falha ao ler versão do cache (key=%s)", key)
        return None


def bump_version(key: str):
    # Invalida o grupo com um comando só: as chaves antigas deixam de ser lidas e expiram pelo TTL.
    try:
        redis_client.incr(key)
    except redis.RedisError:
        logger.exception("Falha ao mudar versão do cache (key=%s)", key)


def delete_cache_pattern(pattern: str):
    # Varre o Redis inteiro (scan_iter não o bloqueia, ao contrário de keys()).
    # Hoje só os testes usam; para invalidar em rota, prefira bump_version.
    try:
        keys = list(redis_client.scan_iter(match=pattern))
        if keys:
            redis_client.delete(*keys)
    except redis.RedisError:
        logger.exception("Falha ao apagar cache (pattern=%s)", pattern)
