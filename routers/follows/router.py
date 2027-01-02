from fastapi import APIRouter, Query, Request, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import select

from services.db import DbDep
from services.models.users import User
from services.security import CurrentUser
from services.request_log import log_request
from services.models.follows import Follows

from .schemas import FollowsIn, FollowsOut

router = APIRouter(tags=["follows"])


@router.post("/follow", response_model=FollowsOut)
@log_request
def follow_user(
    request: Request,
    user: CurrentUser,
    db: DbDep,
    data: FollowsIn
):
    if data.followee_id == user.id:
        raise HTTPException(400, "Você não pode seguir a si mesmo")

    user_followee = db.get(User, data.followee_id)
    if user_followee is None:
        raise HTTPException(404, "Não foi possivel identificar o usuário.")
    
    db.add(Follows(follower_id=user.id, followee_id=data.followee_id))
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "Você já segue este usuário")

    return FollowsOut(followee_id=data.followee_id, follow_msg=f"{user_followee.username} seguido.")



