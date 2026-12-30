import ipaddress
import logging
import time
from functools import wraps

from fastapi import HTTPException, Request
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from services.db import engine
from services.models.logs import Logs
from services.security import COOKIE_NAME

logger = logging.getLogger(__name__)

SENSITIVE_KEYS = ("password", "token", "secret", "authorization", "cookie", COOKIE_NAME)


def normalize_ip(ip: str | None) -> str | None:
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if address.version == 6 and address.ipv4_mapped:
        return str(address.ipv4_mapped)
    if ip == "::1":
        return "127.0.0.1"
    return str(address)


def get_client_ip(request: Request) -> str | None:
    # Os headers podem ser forjados pelo cliente; só são confiáveis atrás de um proxy que os sobrescreva.
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return normalize_ip(forwarded.split(",")[0].strip())
    host = request.client.host if request.client else None
    return normalize_ip(request.headers.get("x-real-ip") or host)


def mask_sensitive_data(data):
    if isinstance(data, dict):
        return {
            key: "***" if any(word in key.lower() for word in SENSITIVE_KEYS) else mask_sensitive_data(value)
            for key, value in data.items()
        }
    if isinstance(data, list):
        return [mask_sensitive_data(item) for item in data]
    return data


def save_log(request: Request, kwargs: dict, status_code: int, elapsed: float, error: str | None) -> None:
    client_type = None
    if request.headers.get("authorization"):
        client_type = "mobile"
    elif request.cookies.get(COOKIE_NAME):
        client_type = "web"

    # `data` é o nome do parâmetro de corpo nas rotas. Os demais kwargs (db, user) não são gravados.
    data = kwargs.get("data")

    with Session(engine) as log_session:
        log_session.add(
            Logs(
                path=request.url.path,
                method=request.method,
                user_id=getattr(kwargs.get("user"), "id", None) or getattr(request.state, "user_id", None),
                status_code=status_code,
                time_request=elapsed,
                client_type=client_type,
                query_params=mask_sensitive_data(dict(request.query_params)),
                path_params=mask_sensitive_data(dict(request.path_params)),
                body=mask_sensitive_data(data.model_dump(mode="json")) if data else None,
                ip=get_client_ip(request),
                error=error,
            )
        )
        log_session.commit()

# configurar alertas para FALHAS CRITICAS (telegram ou whatsapp)
def log_request(func):
    """Registra a requisição na tabela `logs`. A rota precisa receber `request: Request`.
    Usa sessão própria (não a do endpoint) pra o log sobreviver mesmo se a transação
    de negócio der rollback, e nunca deixa falha de log derrubar a resposta real."""

    @wraps(func)
    def wrapper(*args, **kwargs):
        request: Request | None = kwargs.get("request")
        started_at = time.perf_counter()
        route = request.scope.get("route") if request else None
        status_code = getattr(route, "status_code", None) or 200
        error = None

        try:
            return func(*args, **kwargs)
        except HTTPException as exc:
            status_code = exc.status_code
            error = str(exc.detail)
            raise
        except Exception as exc:
            status_code = 500
            # A mensagem do SQLAlchemy traz os valores da query (hash de senha, por exemplo).
            error = type(exc).__name__ if isinstance(exc, SQLAlchemyError) else f"{type(exc).__name__}: {exc}"
            raise
        finally:
            if request:
                # Devolve a conexão da rota ao pool antes de o log pedir a dele.
                if "db" in kwargs:
                    kwargs["db"].close()
                    
                try:
                    save_log(request, kwargs, status_code, time.perf_counter() - started_at, error)
                except Exception:
                    logger.exception("Falha ao gravar log de requisição")

    return wrapper
