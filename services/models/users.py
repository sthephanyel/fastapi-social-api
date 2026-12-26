from datetime import datetime

from sqlmodel import Field, SQLModel

from services.models.base import now, timestamp


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True)
    password_hash: str
    created_at: datetime = timestamp(default_factory=now)
