from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Request, Response
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from services.db import DbDep
from services.models.users import User
from services.rate_limit import limiter
from services.security import (
    COOKIE_NAME,
    CurrentUser,
    end_all_sessions,
    end_session,
    hash_password,
    start_session,
    verify_password,
)
from services.request_log import log_request

from .schemas import Credentials, UserOut

router = APIRouter(tags=["auth"])


@router.post("/register", status_code=201, response_model=UserOut)
@limiter.limit("5/minute")
@log_request
def register(request: Request, data: Credentials, db: DbDep):
    user = User(username=data.username, password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Este nome de usuário já existe.")
    db.refresh(user)
    request.state.user_id = user.id
    return user


@router.post("/login", response_model=UserOut)
@limiter.limit("5/minute")
@log_request
def login(request: Request, data: Credentials, response: Response, db: DbDep):
    user = db.exec(select(User).where(User.username == data.username)).first()
    if not verify_password(data.password, user.password_hash if user else None):
        raise HTTPException(401, "Usuário ou senha inválidos.")
    start_session(db, user.id, response)
    request.state.user_id = user.id
    return user


@router.post("/logout", status_code=204)
@log_request
def logout(request: Request, response: Response, db: DbDep, token: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None):
    request.state.user_id = end_session(db, token, response)


@router.post("/logout/all", status_code=204)
@log_request
def logout_all(
    request: Request,
    response: Response,
    user: CurrentUser,
    db: DbDep,
    token: Annotated[str, Cookie(alias=COOKIE_NAME)],
):
    end_all_sessions(db, user.id, token, response)


@router.get("/me", response_model=UserOut)
@log_request
def me(request: Request, user: CurrentUser):
    return user
