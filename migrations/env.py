import os

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlmodel import SQLModel

from services.models import logs, posts, sessions, users, follows  # noqa: F401  (registra as tabelas)

load_dotenv()

engine = create_engine(os.environ["DATABASE_URL"])

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=SQLModel.metadata)
    with context.begin_transaction():
        context.run_migrations()
