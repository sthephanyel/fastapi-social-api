from datetime import datetime

from sqlmodel import Field, SQLModel

from services.models.base import now, timestamp


class Post(SQLModel, table=True):
    __tablename__ = "posts"

    id: int | None = Field(default=None, primary_key=True)
    author_id: int = Field(foreign_key="users.id", index=True)
    content: str
    created_at: datetime = timestamp(default_factory=now)
