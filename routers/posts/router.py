from fastapi import APIRouter, Query, Request
from sqlmodel import col, select

from services.db import DbDep
from services.models.posts import Post
from services.models.users import User
from services.security import CurrentUser
from services.request_log import log_request
from services.cache import bump_version, get_cache, get_version, set_cache

from .schemas import PostIn, PostOut

POSTS_CACHE_TTL = 60
POSTS_VERSION_KEY = "posts:version"
router = APIRouter(tags=["posts"])


def to_output(post: Post, author: str) -> PostOut:
    return PostOut(id=post.id, author=author, content=post.content, created_at=post.created_at)


@router.post("/posts", status_code=201, response_model=PostOut)
@log_request
def create_post(request: Request, data: PostIn, user: CurrentUser, db: DbDep):
    post = Post(author_id=user.id, content=data.content)
    db.add(post)
    db.commit()
    bump_version(POSTS_VERSION_KEY)
    db.refresh(post)
    return to_output(post, user.username)


@router.get("/posts", response_model=list[PostOut])
@log_request
def list_posts(
    request: Request,
    user: CurrentUser,
    db: DbDep,
    limit: int = Query(20, ge=1, le=50),
    before_id: int | None = Query(None, ge=1),
):
    # A versão é lida antes do banco: se alguém publicar no meio, a lista velha
    # fica gravada na versão antiga e ninguém mais a lê.
    version = get_version(POSTS_VERSION_KEY)
    key = None if version is None else f"posts:v{version}:limit={limit}:before={before_id}"
    cached = get_cache(key) if key else None
    if cached is not None:
        return cached

    query = select(Post, User.username).join(User).order_by(col(Post.id).desc()).limit(limit)
    if before_id:
        query = query.where(Post.id < before_id)

    posts = [to_output(post, author) for post, author in db.exec(query).all()]
    if key:
        set_cache(key, [post.model_dump(mode="json") for post in posts], ttl=POSTS_CACHE_TTL)
    return posts
