from unittest.mock import patch

from tests.base import ApiTestCase, app, engine  # noqa: I001  (configura o banco de teste)

import redis
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from services import cache
from services.models.sessions import UserSession


class SessionsTest(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.login()
        self.phone = TestClient(app)
        self.addCleanup(self.phone.close)
        self.phone.post("/login", json={"username": "ana", "password": "senha-de-teste-1"})
        self.tokens = [self.client.cookies["session"], self.phone.cookies["session"]]

    def status(self, token):
        with TestClient(app, cookies={"session": token}) as client:
            return client.get("/me").status_code

    def revoked(self):
        with Session(engine) as db:
            return [session.revoked_at is not None for session in db.exec(select(UserSession)).all()]

    def test_me_returns_only_id_and_username(self):
        response = self.client.get("/me")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.json()), {"id", "username"})
        self.assertEqual(response.json()["username"], "ana")

    def test_me_requires_a_session(self):
        self.client.cookies.clear()
        self.assertEqual(self.client.get("/me").status_code, 401)
        self.assertEqual(self.client.post("/logout/all").status_code, 401)

    def test_logout_all_revokes_every_cached_session_of_the_user_only(self):
        with TestClient(app) as other:
            other.post("/register", json={"username": "bia", "password": "senha-de-teste-1"})
            other.post("/login", json={"username": "bia", "password": "senha-de-teste-1"})
            # Deixa as sessões no cache antes de revogar.
            self.assertEqual([self.status(token) for token in self.tokens], [200, 200])

            response = self.client.post("/logout/all")

            self.assertEqual(response.status_code, 204)
            self.assertIn("session=", response.headers["set-cookie"])
            self.assertEqual([self.status(token) for token in self.tokens], [401, 401])
            self.assertEqual(other.get("/me").status_code, 200)
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.client.get("/me").status_code, 200)

    def test_redis_down_refuses_logout_all(self):
        down = redis.from_url("redis://localhost:1", socket_connect_timeout=0.2)
        with patch.object(cache, "redis_client", down), self.assertLogs("services.cache", "ERROR"):
            response = self.client.post("/logout/all")
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("set-cookie", response.headers)
        self.assertEqual(self.revoked(), [False, False])

    def test_partial_redis_failure_can_be_retried(self):
        real_set = cache.redis_client.set
        markers = []

        def fail_on_second_marker(key, value, *args, **kwargs):
            if "revoked" in value:
                markers.append(key)
                if len(markers) == 2:
                    raise redis.ConnectionError("queda no meio")
            return real_set(key, value, *args, **kwargs)

        with patch.object(cache.redis_client, "set", fail_on_second_marker), \
                self.assertLogs("services.cache", "ERROR"):
            self.assertEqual(self.client.post("/logout/all").status_code, 503)

        self.assertEqual(self.client.get("/me").status_code, 200)
        self.assertEqual(self.client.post("/logout/all").status_code, 204)
        self.assertEqual([self.status(token) for token in self.tokens], [401, 401])
