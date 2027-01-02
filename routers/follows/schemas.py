from pydantic import BaseModel

class FollowsIn(BaseModel):
    # usuario logado já é o que clicou em "Seguir"
    # follower_id: int
    followee_id: int

class FollowsOut(BaseModel):
    followee_id: int
    follow_msg: str