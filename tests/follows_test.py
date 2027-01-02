from tests.base import ApiTestCase, engine  # noqa: I001  (configura o banco de teste)

from sqlmodel import Session, select

from services.models.follows import Follows


class FollowsTest(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.ana = self.register("ana").json()["id"]
        self.bia = self.register("bia").json()["id"]
        self.login("ana")

    def follow(self, followee_id):
        return self.client.post("/follow", json={"followee_id": followee_id})

    def stored(self):
        with Session(engine) as db:
            return [(row.follower_id, row.followee_id) for row in db.exec(select(Follows)).all()]

    def test_follow_records_who_follows_whom(self):
        response = self.follow(self.bia)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), {"followee_id": self.bia, "follow_msg": "bia seguido."})
        self.assertEqual(self.stored(), [(self.ana, self.bia)])

    def test_follow_twice_is_rejected(self):
        self.follow(self.bia)
        self.assertEqual(self.follow(self.bia).status_code, 409)
        self.assertEqual(self.stored(), [(self.ana, self.bia)])

    def test_cannot_follow_self_or_unknown_user(self):
        self.assertEqual(self.follow(self.ana).status_code, 400)
        self.assertEqual(self.follow(999).status_code, 404)
        self.assertEqual(self.stored(), [])

    def test_follow_requires_a_session(self):
        self.client.cookies.clear()
        self.assertEqual(self.follow(self.bia).status_code, 401)
        self.assertEqual(self.stored(), [])
