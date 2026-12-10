import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import meta


CONFIG = {
    "client_id": "test-client",
    "client_secret": "test-secret",
    "redirect_uri": "https://social.test/callback",
    "graph_version": "v27.0",
}
ACCOUNT = {"id": "12", "name": "Sample Page", "access_token": "page-token", "expires_at": None}
IMAGE = "https://images.example.org/cover.jpg"


class MetaTests(unittest.TestCase):
    def test_authorization_scopes_and_callback(self):
        for platform in meta.SCOPES:
            with self.subTest(platform=platform):
                url = urlsplit(meta.authorize(platform, CONFIG, "test-state", "unused"))
                params = parse_qs(url.query)
                self.assertEqual(params["scope"], [meta.SCOPES[platform]])
                self.assertEqual(params["state"], ["test-state"])
                self.assertEqual(params["redirect_uri"], [CONFIG["redirect_uri"]])
                self.assertNotIn("client_secret", params)
        url = meta.authorize("instagram", {**CONFIG, "config_id": "55"}, "state", "")
        self.assertEqual(parse_qs(urlsplit(url).query)["config_id"], ["55"])
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            meta.authorize("threads", {**CONFIG, "redirect_uri": "http://localhost/cb"}, "state", "")

    @patch("meta.request")
    def test_instagram_discovers_linked_accounts_across_pages(self, request):
        request.side_effect = [
            {"access_token": "short"}, {"access_token": "long"},
            {"data": [{"id": "9", "name": "Unlinked", "access_token": "p0"}],
             "paging": {"next": "https://irrelevant.example", "cursors": {"after": "cursor"}}},
            {"data": [{"id": "10", "name": "Page", "access_token": "p1",
                       "instagram_business_account": {"id": "22", "username": "brand"}}]},
        ]
        accounts = meta.exchange("instagram", CONFIG, "oauth-code", "")
        self.assertEqual(accounts, [{"id": "22", "name": "brand", "access_token": "p1", "expires_at": None}])
        first, second, third, fourth = request.call_args_list
        self.assertEqual(first.kwargs["query"]["code"], "oauth-code")
        self.assertEqual(second.kwargs["query"]["fb_exchange_token"], "short")
        self.assertEqual(third.kwargs["headers"]["Authorization"], "Bearer long")
        self.assertEqual(third.args[0], fourth.args[0])
        self.assertEqual(fourth.kwargs["query"]["after"], "cursor")

    @patch("meta.request")
    def test_facebook_discovery_requires_publishable_pages(self, request):
        request.side_effect = [
            {"access_token": "short"}, {"access_token": "long"},
            {"data": [{"id": "20", "access_token": "unused", "tasks": ["ANALYZE"]}]},
        ]
        with self.assertRaisesRegex(ValueError, "permission to create"):
            meta.exchange("facebook", CONFIG, "code", "")

    @patch("meta.time.time", return_value=1000)
    @patch("meta.request")
    def test_threads_token_exchange_and_refresh(self, request, now):
        request.side_effect = [
            {"access_token": "short"}, {"access_token": "long", "expires_in": 5000000},
            {"id": "5", "username": "holly"}, {"access_token": "new", "expires_in": 5000000},
        ]
        account, = meta.exchange("threads", CONFIG, "code", "")
        self.assertEqual(account, {"id": "5", "name": "holly", "access_token": "long", "expires_at": 5001000})
        now.return_value = 5000000
        renewed = meta.refresh("threads", CONFIG, account)
        self.assertEqual(renewed["expires_at"], 10000000)
        self.assertEqual(renewed["access_token"], "new")
        self.assertEqual(request.call_args.kwargs["query"]["access_token"], "long")
        now.return_value = 10000100
        with self.assertRaisesRegex(ValueError, "expired"):
            meta.refresh("threads", CONFIG, renewed)

    @patch("meta.request")
    def test_facebook_publish_text_and_photo(self, request):
        request.side_effect = [{"id": "12_34"}, {"post_id": "12_35", "id": "35"}]
        self.assertEqual(meta.publish("facebook", CONFIG, ACCOUNT, "News", None), "12_34")
        self.assertEqual(meta.publish("facebook", CONFIG, ACCOUNT, "Photo", IMAGE), "12_35")
        first, second = request.call_args_list
        self.assertTrue(first.args[0].endswith("/12/feed"))
        self.assertEqual(first.kwargs["form"], {"message": "News"})
        self.assertTrue(second.args[0].endswith("/12/photos"))
        self.assertEqual(second.kwargs["form"], {"url": IMAGE, "caption": "Photo"})

    @patch("meta.time.sleep")
    @patch("meta.request")
    def test_container_readiness_before_publish(self, request, sleep):
        for platform, image_url, field, edge in [
            ("instagram", IMAGE, "status_code", "media_publish"),
            ("threads", None, "status", "threads_publish"),
            ("threads", IMAGE, "status", "threads_publish"),
        ]:
            with self.subTest(platform=platform, image_url=image_url):
                request.reset_mock()
                request.side_effect = [{"id": "77"}, {field: "IN_PROGRESS"}, {field: "FINISHED"}, {"id": "78"}]
                self.assertEqual(meta.publish(platform, CONFIG, ACCOUNT, "Hello", image_url), "78")
                self.assertEqual(request.call_count, 4)
                if platform == "threads":
                    params = request.call_args_list[0].kwargs["form"]
                    self.assertEqual(params["media_type"], "IMAGE" if image_url else "TEXT")
                self.assertTrue(request.call_args.args[0].endswith("/12/" + edge))
                self.assertEqual(request.call_args.kwargs["form"], {"creation_id": "77"})

    @patch("meta.request")
    def test_invalid_or_failed_media_is_not_published(self, request):
        with self.assertRaisesRegex(ValueError, "public JPEG"):
            meta.publish("instagram", CONFIG, ACCOUNT, "Hello", None)
        request.assert_not_called()
        request.side_effect = [{"id": "77"}, {"status_code": "ERROR"}]
        with self.assertRaisesRegex(ValueError, "ERROR"):
            meta.publish("instagram", CONFIG, ACCOUNT, "Hello", IMAGE)
        self.assertEqual(request.call_count, 2)


if __name__ == "__main__":
    unittest.main()
