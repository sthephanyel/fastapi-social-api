from tests.base import ApiTestCase, engine, limiter  # noqa: I001  (configura o banco de teste)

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

    def follow_many(self, total):
        limiter.enabled = False
        self.addCleanup(setattr, limiter, "enabled", True)
        ids = [self.register(f"user{number}").json()["id"] for number in range(total)]
        for followee_id in ids:
            self.follow(followee_id)
        return ids

    def test_list_tells_whether_there_is_a_next_page(self):
        ids = self.follow_many(4)

        first = self.client.get("/follow?limit=2").json()
        last = self.client.get(f"/follow?limit=2&offset={first['next']}").json()

        self.assertEqual((first["next"], last["next"]), (1, None))
        self.assertEqual([user["id"] for user in first["items"] + last["items"]], ids[::-1])
        self.assertEqual(set(first["items"][0]), {"id", "username"})

    def test_empty_list_has_no_next_page(self):
        self.assertEqual(self.client.get("/follow").json(), {"items": [], "next": None})

    def test_invalid_pagination_is_rejected(self):
        for query in ("offset=-1", "limit=0", "limit=-1", "limit=11"):
            self.assertEqual(self.client.get(f"/follow?{query}").status_code, 422, query)
