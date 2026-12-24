from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class PostIn(BaseModel):
    content: str = Field(max_length=500)

    @field_validator("content")
    @classmethod
    def not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("O post não pode ser vazio.")
        return value


class PostOut(BaseModel):
    id: int
    author: str
    content: str
    created_at: datetime
