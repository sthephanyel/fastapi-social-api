import os
from typing import Annotated

from fastapi import Depends
from sqlmodel import Session, SQLModel, create_engine

from services.models import posts, sessions, users, logs  # noqa: F401  (registra as tabelas)

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)


def get_db():
    with Session(engine) as db:
        yield db


DbDep = Annotated[Session, Depends(get_db)]


def create_tables() -> None:
    SQLModel.metadata.create_all(engine)
