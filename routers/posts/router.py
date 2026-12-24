from fastapi import APIRouter, Query
from sqlmodel import col, select

from services.db import DbDep
from services.models import Post, User
from services.security import CurrentUser

from .schemas import PostIn, PostOut

router = APIRouter(tags=["posts"])


def to_output(post: Post, author: str) -> PostOut:
    return PostOut(id=post.id, author=author, content=post.content, created_at=post.created_at)


@router.post("/posts", status_code=201, response_model=PostOut)
def create_post(data: PostIn, user: CurrentUser, db: DbDep):
    post = Post(author_id=user.id, content=data.content)
    db.add(post)
    db.commit()
    db.refresh(post)
    return to_output(post, user.username)


@router.get("/posts", response_model=list[PostOut])
def list_posts(
    user: CurrentUser,
    db: DbDep,
    limit: int = Query(20, ge=1, le=50),
    before_id: int | None = Query(None, ge=1),
):
    query = select(Post, User.username).join(User).order_by(col(Post.id).desc()).limit(limit)
    if before_id:
        query = query.where(Post.id < before_id)
    return [to_output(post, author) for post, author in db.exec(query).all()]
