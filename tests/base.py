"""Banco próprio para testes (`social_test`). Importe antes de qualquer módulo da aplicação."""
import os
import unittest

import psycopg2

SERVER = "postgresql://social:social@localhost:5436"
TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", f"{SERVER}/social_test")

# Os testes apagam as tabelas: nunca rodar fora de um banco de teste.
if not TEST_DATABASE_URL.endswith("_test"):
    raise SystemExit("TEST_DATABASE_URL precisa apontar para um banco terminado em _test.")


def _create_database() -> None:
    server, name = TEST_DATABASE_URL.rsplit("/", 1)
    admin = psycopg2.connect(f"{server}/postgres")
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,))
        if cur.fetchone() is None:
            cur.execute(f'CREATE DATABASE "{name}"')
    admin.close()


_create_database()
# Sempre o Redis local, no banco 15: o REDIS_URL do .env pode apontar para um servidor real.
TEST_REDIS_URL = "redis://localhost:6382/15"
os.environ.update(
    DATABASE_URL=TEST_DATABASE_URL, REDIS_URL=TEST_REDIS_URL, COOKIE_SECURE="false", SESSION_DAYS="7"
)

from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import SQLModel  # noqa: E402

from main import app  # noqa: E402
from services.cache import delete_cache_pattern  # noqa: E402
from services.db import engine  # noqa: E402
from services.rate_limit import limiter  # noqa: E402

PASSWORD = "senha-de-teste-1"


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        SQLModel.metadata.drop_all(engine)
        SQLModel.metadata.create_all(engine)
        limiter.reset()
        delete_cache_pattern("posts:*")
        delete_cache_pattern("session:*")
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def register(self, username="ana", password=PASSWORD):
        return self.client.post("/register", json={"username": username, "password": password})

    def login(self, username="ana", password=PASSWORD):
        return self.client.post("/login", json={"username": username, "password": password})
