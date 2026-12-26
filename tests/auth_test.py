from datetime import timedelta

from tests.base import ApiTestCase, engine

from sqlmodel import Session, select

from services.models.base import now
from services.models.sessions import UserSession


class AuthTest(ApiTestCase):
    def test_register_hides_password_and_rejects_duplicate(self):
        response = self.register("Ana")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(set(response.json()), {"id", "username"})
        self.assertEqual(response.json()["username"], "ana")
        self.assertEqual(self.register("ANA").status_code, 409)

    def test_login_sets_http_only_cookie_and_stores_only_hash(self):
        self.register()
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertIn("HttpOnly", response.headers["set-cookie"])
        with Session(engine) as db:
            stored = db.exec(select(UserSession)).one()
        self.assertNotEqual(stored.token_hash, self.client.cookies["session"])

    def test_wrong_password_and_unknown_user_look_the_same(self):
        self.register()
        wrong = self.login(password="outra-senha-1")
        unknown = self.login(username="ninguem")
        self.assertEqual((wrong.status_code, unknown.status_code), (401, 401))
        self.assertEqual(wrong.json(), unknown.json())

    def test_token_is_useless_after_logout(self):
        self.register()
        self.login()
        token = self.client.cookies["session"]
        self.assertEqual(self.client.post("/logout").status_code, 204)
        self.client.cookies.set("session", token)
        self.assertEqual(self.client.get("/posts").status_code, 401)

    def test_expired_session_is_rejected(self):
        self.register()
        self.login()
        with Session(engine) as db:
            session = db.exec(select(UserSession)).one()
            session.expires_at = now() - timedelta(seconds=1)
            db.add(session)
            db.commit()
        self.assertEqual(self.client.get("/posts").status_code, 401)

    def test_login_is_rate_limited(self):
        statuses = [self.login().status_code for _ in range(6)]
        self.assertEqual(statuses[-1], 429)
