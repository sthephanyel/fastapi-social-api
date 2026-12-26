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

    def test_records_request_details_and_masks_password(self):
        self.register()
        self.login()
        self.client.post("/posts", json={"content": "oi"})
        self.client.get("/posts?limit=5", headers={"x-forwarded-for": "::ffff:10.0.0.1, 10.0.0.2"})

        with Session(engine) as db:
            register, _, create, listing = db.exec(select(Logs).order_by(col(Logs.id))).all()

        self.assertEqual(register.body, {"username": "ana", "password": "***"})
        self.assertEqual((create.path, create.status_code, create.body), ("/posts", 201, {"content": "oi"}))
        self.assertEqual(create.user_id, register.user_id)
        self.assertEqual((listing.query_params, listing.body, listing.ip), ({"limit": "5"}, None, "10.0.0.1"))

    def test_records_error_detail(self):
        self.login(password="senha-errada-1")

        with Session(engine) as db:
            row = db.exec(select(Logs)).one()

        self.assertEqual(row.error, "Usuário ou senha inválidos.")
