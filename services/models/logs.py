from datetime import datetime

from sqlmodel import Field, SQLModel

from services.models.base import now, timestamp

from sqlalchemy import JSON, Column, ForeignKey


class Logs(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = timestamp(default_factory=now)
    path: str | None = Field(default=None, index=True)
    method: str | None = Field(default=None, index=True)
    user_id: int | None = Field(
        default=None,
        sa_column=Column(
            ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
    )
    status_code: int | None = Field(default=None, index=True)
    time_request: float | None = Field(default=None, index=True)
    client_type: str | None = Field(default=None, index=True)
    query_params: dict | None = Field(default=None, sa_column=Column(JSON))
    path_params: dict | None = Field(default=None, sa_column=Column(JSON))
    body: dict | None = Field(default=None, sa_column=Column(JSON))
    ip: str | None = Field(default=None, index=True)
    error: str | None = Field(default=None)
