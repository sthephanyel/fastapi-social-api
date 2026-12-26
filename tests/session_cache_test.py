from datetime import timedelta
from unittest.mock import patch

from tests.base import ApiTestCase, engine  # noqa: I001  (configura o banco de teste)

import redis
from sqlmodel import Session, select

from services import cache
from services.models.base import now
from services.models.sessions import UserSession
from services.security import hash_token, session_cache_key


class SessionCacheTest(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.login()
        self.token = self.client.cookies["session"]
        self.key = session_cache_key(hash_token(self.token))

    def redis_down(self):
        down = redis.from_url("redis://localhost:1", socket_connect_timeout=0.2)
        return patch.object(cache, "redis_client", down)

    def stored(self):
        with Session(engine) as db:
            return db.exec(select(UserSession)).one()

    def test_cached_session_skips_database_and_keeps_no_secrets(self):
        self.assertEqual(self.client.get("/posts").status_code, 200)
        self.assertEqual(set(cache.get_cache(self.key)), {"user_id", "username"})

        with patch.object(Session, "get", side_effect=AssertionError("consultou o banco")):
            self.assertEqual(self.client.get("/posts").status_code, 200)

    def test_logout_revokes_cached_session_and_late_write_does_not_revive_it(self):
        self.client.get("/posts")
        stale = cache.get_cache(self.key)
        self.assertEqual(self.client.post("/logout").status_code, 204)

        cache.set_cache(self.key, stale, ttl=60, only_if_missing=True)

        self.client.cookies.set("session", self.token)
        self.assertEqual(self.client.get("/posts").status_code, 401)

    def test_cache_never_outlives_the_session(self):
        with Session(engine) as db:
            session = db.exec(select(UserSession)).one()
            session.expires_at = now() + timedelta(seconds=10)
            db.add(session)
            db.commit()

        self.client.get("/posts")

        self.assertLessEqual(cache.redis_client.ttl(self.key), 10)

    def test_redis_down_reads_database_and_refuses_logout(self):
        with self.redis_down(), self.assertLogs("services.cache", "ERROR"):
            self.assertEqual(self.client.get("/posts").status_code, 200)
            response = self.client.post("/logout")

        self.assertEqual(response.status_code, 503)
        self.assertNotIn("set-cookie", response.headers)
        self.assertIsNone(self.stored().revoked_at)
        self.assertEqual(self.client.post("/logout").status_code, 204)
        self.assertIsNotNone(self.stored().revoked_at)
