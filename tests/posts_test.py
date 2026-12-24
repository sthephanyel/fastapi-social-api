from tests.base import ApiTestCase


class PostsTest(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.register()

    def test_requires_session(self):
        self.assertEqual(self.client.get("/posts").status_code, 401)
        self.assertEqual(self.client.post("/posts", json={"content": "oi"}).status_code, 401)

    def test_create_and_paginate_newest_first(self):
        self.login()
        for text in ("um", "dois", "três"):
            self.assertEqual(self.client.post("/posts", json={"content": text}).status_code, 201)
        first = self.client.get("/posts", params={"limit": 2}).json()
        self.assertEqual([p["content"] for p in first], ["três", "dois"])
        self.assertEqual(first[0]["author"], "ana")
        rest = self.client.get("/posts", params={"before_id": first[-1]["id"]}).json()
        self.assertEqual([p["content"] for p in rest], ["um"])

    def test_rejects_blank_content_and_large_limit(self):
        self.login()
        self.assertEqual(self.client.post("/posts", json={"content": "   "}).status_code, 422)
        self.assertEqual(self.client.get("/posts", params={"limit": 500}).status_code, 422)
