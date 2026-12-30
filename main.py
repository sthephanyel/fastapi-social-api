import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from slowapi import _rate_limit_exceeded_handler  # noqa: E402
from slowapi.errors import RateLimitExceeded  # noqa: E402

from routers.auth.router import router as auth_router  # noqa: E402
from routers.posts.router import router as posts_router  # noqa: E402
from services.db import create_tables  # noqa: E402
from services.rate_limit import limiter  # noqa: E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    yield


app = FastAPI(title="Rede Social API", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# allow_credentials=True exige origem explícita -- "*" é rejeitado pelo
# browser quando cookies estão envolvidos (requisito do fetch/CORS spec).
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("WEB_APP_ORIGIN", "http://localhost:3000")],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

app.include_router(auth_router)
app.include_router(posts_router)
