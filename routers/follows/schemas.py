from pydantic import BaseModel

class FollowsIn(BaseModel):
    # usuario logado já é o que clicou em "Seguir"
    # follower_id: int
    followee_id: int

class FollowsOut(BaseModel):
    followee_id: int
    follow_msg: str

class FollowsList(BaseModel):
    id: int
    username: str

class FollowsPage(BaseModel):
    items: list[FollowsList]
    # Número da próxima página (valor de `offset`); None quando esta é a última.
    next: int | None
