from unittest.mock import patch

from tests.base import ApiTestCase  # noqa: I001  (configura o banco de teste)

import redis

from services import cache


class PostsCacheTest(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.register()
        self.login()

    def publish(self, content):
        return self.client.post("/posts", json={"content": content})

    def feed(self, query=""):
        response = self.client.get(f"/posts{query}")
        self.assertEqual(response.status_code, 200)
        return [post["content"] for post in response.json()]

    def test_second_read_comes_from_cache(self):
        self.publish("oi")
        first = self.client.get("/posts").json()

        with patch("routers.posts.router.select", side_effect=AssertionError("consultou o banco")):
            self.assertEqual(self.client.get("/posts").json(), first)

    def test_new_post_invalidates_cache(self):
        self.assertEqual(self.feed(), [])
        self.publish("um")
        self.assertEqual(self.feed(), ["um"])
        self.publish("dois")
        self.assertEqual(self.feed(), ["dois", "um"])

    def test_publishing_changes_version_without_scanning(self):
        with patch.object(cache.redis_client, "scan_iter", side_effect=AssertionError("varreu o Redis")):
            self.publish("um")
            self.publish("dois")

        self.assertEqual(cache.get_version("posts:version"), 2)

    def test_late_write_of_old_list_is_not_served(self):
        self.assertEqual(self.feed(), [])
        self.publish("um")
        cache.set_cache("posts:v0:limit=20:before=None", [], ttl=60)

        self.assertEqual(self.feed(), ["um"])

    def test_each_page_has_its_own_key(self):
        self.publish("um")
        self.publish("dois")
        self.assertEqual(self.feed("?limit=1"), ["dois"])
        self.assertEqual(self.feed(), ["dois", "um"])
        newest_id = self.client.get("/posts").json()[0]["id"]
        self.assertEqual(self.feed(f"?before_id={newest_id}"), ["um"])

    def test_redis_down_falls_back_to_database(self):
        down = redis.from_url("redis://localhost:1", socket_connect_timeout=0.2)

        with patch.object(cache, "redis_client", down), self.assertLogs("services.cache", "ERROR"):
            self.assertEqual(self.publish("oi").status_code, 201)
            self.assertEqual(self.feed(), ["oi"])
