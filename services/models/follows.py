from datetime import datetime

from sqlmodel import Field, SQLModel

from services.models.base import now, timestamp

class Follows(SQLModel, table=True):
    __tablename__ = "follows"

    follower_id: int = Field(foreign_key="users.id", primary_key=True,index=True)
    followee_id: int = Field(foreign_key="users.id", primary_key=True,index=True)
    created_at: datetime = timestamp(default_factory=now)