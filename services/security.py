import hashlib
import os
import secrets
from dataclasses import dataclass
from datetime import timedelta
from typing import Annotated

import redis
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Cookie, Depends, HTTPException, Response
from sqlmodel import col, select

from services.cache import get_cache, set_cache
from services.db import DbDep
from services.models.base import now
from services.models.sessions import UserSession
from services.models.users import User

COOKIE_NAME = "session"
SESSION_CACHE_TTL = 60
SESSION_LIFETIME = timedelta(days=int(os.getenv("SESSION_DAYS", "7")))
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "true").lower() == "true"

_hasher = PasswordHasher()
# Usado quando o usuário não existe, para o login levar o mesmo tempo.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        _hasher.verify(password_hash or _DUMMY_HASH, password)
    except VerifyMismatchError:
        return False
    return password_hash is not None


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def session_cache_key(token_hash: str) -> str:
    return f"session:{token_hash}"


def seconds_left(session: UserSession) -> int:
    return int((session.expires_at - now()).total_seconds())


def start_session(db: DbDep, user_id: int, response: Response) -> None:
    token = secrets.token_urlsafe(32)
    db.add(UserSession(token_hash=hash_token(token), user_id=user_id, expires_at=now() + SESSION_LIFETIME))
    db.commit()
    response.set_cookie(
        COOKIE_NAME, token, max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True, secure=COOKIE_SECURE, samesite="lax",
    )


def mark_revoked(session: UserSession) -> None:
    # O marcador vem antes do banco e dura o que resta da sessão: se o Redis falhar,
    # o logout falha, em vez de deixar em cache uma sessão que continuaria aceita.
    remaining = seconds_left(session)
    if remaining > 0:
        try:
            set_cache(session_cache_key(session.token_hash), {"revoked": True}, ttl=remaining, required=True)
        except redis.RedisError:
            raise HTTPException(503, "Não foi possível sair agora. Tente novamente.")


def end_session(db: DbDep, token: str | None, response: Response) -> int | None:
    session = db.get(UserSession, hash_token(token)) if token else None
    if session:
        mark_revoked(session)
        if session.revoked_at is None:
            session.revoked_at = now()
            db.commit()
    response.delete_cookie(COOKIE_NAME)
    return session.user_id if session else None


def end_all_sessions(db: DbDep, user_id: int, current_token: str, response: Response) -> None:
    sessions = db.exec(
        select(UserSession).where(
            UserSession.user_id == user_id,
            col(UserSession.revoked_at).is_(None),
            UserSession.expires_at > now(),
        )
    ).all()
    # A sessão atual fica por último: se o Redis falhar no meio, ela continua
    # válida e o usuário consegue repetir o pedido.
    current_hash = hash_token(current_token)
    for session in sorted(sessions, key=lambda item: item.token_hash == current_hash):
        mark_revoked(session)
    revoked_at = now()
    for session in sessions:
        session.revoked_at = revoked_at
    db.commit()
    response.delete_cookie(COOKIE_NAME)


@dataclass(frozen=True)
class AuthUser:
    id: int
    username: str


def get_current_user(db: DbDep, token: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None) -> AuthUser:
    unauthorized = HTTPException(401, "Sessão inválida ou expirada.")
    if not token:
        raise unauthorized

    token_hash = hash_token(token)
    key = session_cache_key(token_hash)
    cached = get_cache(key)
    if cached is not None:
        if cached.get("revoked"):
            raise unauthorized
        return AuthUser(id=cached["user_id"], username=cached["username"])

    session = db.get(UserSession, token_hash)
    if not session or session.revoked_at or session.expires_at <= now():
        raise unauthorized
    user = db.get(User, session.user_id)
    auth_user = AuthUser(id=user.id, username=user.username)

    ttl = min(SESSION_CACHE_TTL, seconds_left(session))
    if ttl > 0:
        # only_if_missing: uma leitura atrasada não sobrescreve o marcador de um logout.
        set_cache(key, {"user_id": auth_user.id, "username": auth_user.username}, ttl=ttl, only_if_missing=True)
    # Devolve a conexão ao pool: a rota ainda vai esperar uma thread livre para rodar.
    db.close()
    return auth_user


CurrentUser = Annotated[AuthUser, Depends(get_current_user)]
