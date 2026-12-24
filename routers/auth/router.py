from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Request, Response
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from services.db import DbDep
from services.models import User
from services.rate_limit import limiter
from services.security import COOKIE_NAME, end_session, hash_password, start_session, verify_password

from .schemas import Credentials, UserOut

router = APIRouter(tags=["auth"])


@router.post("/register", status_code=201, response_model=UserOut)
@limiter.limit("5/minute")
def register(request: Request, data: Credentials, db: DbDep):
    user = User(username=data.username, password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Este nome de usuário já existe.")
    db.refresh(user)
    return user


@router.post("/login", response_model=UserOut)
@limiter.limit("5/minute")
def login(request: Request, data: Credentials, response: Response, db: DbDep):
    user = db.exec(select(User).where(User.username == data.username)).first()
    if not verify_password(data.password, user.password_hash if user else None):
        raise HTTPException(401, "Usuário ou senha inválidos.")
    start_session(db, user.id, response)
    return user


@router.post("/logout", status_code=204)
def logout(response: Response, db: DbDep, token: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None):
    end_session(db, token, response)
