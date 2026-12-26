from tests.base import ApiTestCase  # noqa: I001  (configura o banco de teste)

from sqlmodel import Session, col, select

from services.db import engine
from services.models.logs import Logs


class RequestLogTest(ApiTestCase):
    def logged(self):
        with Session(engine) as db:
            rows = db.exec(select(Logs).order_by(col(Logs.id))).all()
            return [(row.path, row.status_code, row.user_id) for row in rows]

    def test_auth_routes_record_user_id(self):
        user_id = self.register().json()["id"]
        self.login()
        self.client.post("/logout")

        self.assertEqual(
            self.logged(),
            [("/register", 201, user_id), ("/login", 200, user_id), ("/logout", 204, user_id)],
        )

    def test_failed_login_and_anonymous_logout_have_no_user(self):
        self.login(password="senha-errada-1")
        self.client.post("/logout")

        self.assertEqual(self.logged(), [("/login", 401, None), ("/logout", 204, None)])
