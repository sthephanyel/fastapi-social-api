from datetime import datetime, timezone

from sqlalchemy import Column, DateTime
from sqlmodel import Field


def now() -> datetime:
    return datetime.now(timezone.utc)


def timestamp(**kwargs):
    return Field(sa_column=Column(DateTime(timezone=True), nullable=False), **kwargs)
