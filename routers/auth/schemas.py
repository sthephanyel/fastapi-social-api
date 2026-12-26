from pydantic import BaseModel, Field, field_validator
from pydantic_core import PydanticCustomError

class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_]+$")
    password: str = Field(max_length=128)

    @field_validator("username")
    @classmethod
    def lowercase(cls, value: str) -> str:
        return value.lower()

    @field_validator("password")
    @classmethod
    def validar_min(cls, value: str) -> str:
        if len(value.replace(' ', '')) < 8:
            raise PydanticCustomError("password_too_short", "A senha precisa ter no mínimo 8 caracteres.")
        return value

class UserOut(BaseModel):
    id: int
    username: str
