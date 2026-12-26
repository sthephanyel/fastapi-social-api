import hashlib
import os
import secrets
from datetime import timedelta
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Cookie, Depends, HTTPException, Response

from services.db import DbDep
from services.models.base import now
from services.models.sessions import UserSession
from services.models.users import User

COOKIE_NAME = "session"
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


def start_session(db: DbDep, user_id: int, response: Response) -> None:
    token = secrets.token_urlsafe(32)
    db.add(UserSession(token_hash=hash_token(token), user_id=user_id, expires_at=now() + SESSION_LIFETIME))
    db.commit()
    response.set_cookie(
        COOKIE_NAME, token, max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True, secure=COOKIE_SECURE, samesite="lax",
    )


def end_session(db: DbDep, token: str | None, response: Response) -> int | None:
    session = db.get(UserSession, hash_token(token)) if token else None
    if session and session.revoked_at is None:
        session.revoked_at = now()
        db.commit()
    response.delete_cookie(COOKIE_NAME)
    return session.user_id if session else None


def get_current_user(db: DbDep, token: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None) -> User:
    session = db.get(UserSession, hash_token(token)) if token else None
    if not session or session.revoked_at or session.expires_at <= now():
        raise HTTPException(401, "Sessão inválida ou expirada.")
    return db.get(User, session.user_id)


CurrentUser = Annotated[User, Depends(get_current_user)]
