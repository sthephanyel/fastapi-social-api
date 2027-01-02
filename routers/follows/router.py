from typing import Annotated
from fastapi import APIRouter, Query, Request, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlmodel import col, select

from services.db import DbDep
from services.models.users import User
from services.security import CurrentUser
from services.request_log import log_request
from services.models.follows import Follows

from .schemas import FollowsIn, FollowsOut, FollowsList, FollowsPage

router = APIRouter(tags=["follows"])

def to_output(followee: User) -> FollowsList:
    return FollowsList(id=followee.id, username=followee.username)



@router.post("/follow", status_code=201, response_model=FollowsOut)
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

@router.get("/follow", response_model=FollowsPage)
@log_request
def follow_list(
    request: Request,
    user: CurrentUser,
    db: DbDep,
    offset: Annotated[int, Query(ge=0)] = 0, # page
    limit: Annotated[int, Query(ge=1, le=10)] = 10,
):
    offset_real = offset * limit
    
    query = (
        select(User.id, User.username)
        .join(Follows, Follows.followee_id == User.id)
        .where(Follows.follower_id == user.id)
        .order_by(col(Follows.created_at).desc(), col(Follows.followee_id).desc())
    )

    # Um registro a mais só para saber se existe próxima página.
    rows = db.exec(query.offset(offset_real).limit(limit + 1)).all()
    return FollowsPage(
        items=[to_output(followee) for followee in rows[:limit]],
        next=offset + 1 if len(rows) > limit else None,
    )
