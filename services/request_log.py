import logging
import time
from functools import wraps

from fastapi import HTTPException, Request
from sqlmodel import Session

from services.db import engine
from services.models.logs import Logs
from services.security import COOKIE_NAME

logger = logging.getLogger(__name__)


def log_request(func):
    """Registra em `logs` path, método, usuário, status da resposta e tempo
    de execução do endpoint decorado. Usa sessão própria (não a do endpoint)
    pra o log sobreviver mesmo se a transação de negócio der rollback, e
    nunca deixa falha de log derrubar a resposta real."""

    @wraps(func)
    def wrapper(*args, **kwargs):
        request: Request | None = kwargs.get("request")
        current_user = kwargs.get("user")
        started_at = time.perf_counter()
        route = request.scope.get("route") if request else None
        status_code = getattr(route, "status_code", None) or 200

        try:
            return func(*args, **kwargs)
        except HTTPException as exc:
            status_code = exc.status_code
            raise
        except Exception:
            status_code = 500
            raise
        finally:
            elapsed = time.perf_counter() - started_at

            client_type = None
            if request:
                if request.headers.get("authorization"):
                    client_type = "mobile"
                elif request.cookies.get(COOKIE_NAME):
                    client_type = "web"

            try:
                with Session(engine) as log_session:
                    log_session.add(
                        Logs(
                            path=request.url.path if request else None,
                            method=request.method if request else None,
                            user_id=getattr(current_user, "id", None)
                            or (getattr(request.state, "user_id", None) if request else None),
                            status_code=status_code,
                            time_request=elapsed,
                            client_type=client_type,
                        )
                    )
                    log_session.commit()
            except Exception:
                logger.exception("Falha ao gravar log de requisição")

    return wrapper
