import unittest
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

import x_linkedin as provider


CONFIG = {"client_id": "client", "client_secret": "secret", "redirect_uri": "https://example.test/cb"}


class MemberAdapters(unittest.TestCase):
    def test_authorization(self):
        for platform in ("x", "linkedin"):
            with self.subTest(platform=platform):
                url = provider.authorize(platform, CONFIG, "random-state", "challenge")
                args = parse_qs(urlsplit(url).query)
                self.assertEqual(args["state"], ["random-state"])
                self.assertEqual(args["redirect_uri"], [CONFIG["redirect_uri"]])
                self.assertNotIn("client_secret", args)
                if platform == "x":
                    self.assertEqual(args["code_challenge_method"], ["S256"])
                    self.assertEqual(args["code_challenge"], ["challenge"])
                    self.assertIn("offline.access", args["scope"][0].split())
                else:
                    self.assertEqual(set(args["scope"][0].split()), {"openid", "profile", "w_member_social"})

    @patch("x_linkedin.request")
    def test_x_exchange_and_refresh_rotation(self, request):
        request.side_effect = [
            {"access_token": "access", "refresh_token": "refresh", "expires_in": 7200},
            {"data": {"id": "11", "username": "member"}},
            {"access_token": "renewed", "refresh_token": "rotated", "expires_in": 3600},
        ]
        with patch("x_linkedin.time.time", return_value=100):
            account, = provider.exchange("x", CONFIG, "code", "verifier")
            renewed = provider.refresh("x", CONFIG, account)
        first, profile, refresh = request.call_args_list
        self.assertEqual(first.kwargs["basic"], ("client", "secret"))
        self.assertEqual(first.kwargs["form"]["code_verifier"], "verifier")
        self.assertEqual(profile.kwargs["headers"], {"Authorization": "Bearer access"})
        self.assertEqual(refresh.kwargs["form"], {"grant_type": "refresh_token", "refresh_token": "refresh"})
        self.assertEqual(account["name"], "@member")
        self.assertEqual(renewed, {"id": "11", "name": "@member", "access_token": "renewed",
                                   "expires_at": 3700, "refresh_token": "rotated"})

    @patch("x_linkedin.request")
    def test_linkedin_personal_post_and_reconnect(self, request):
        request.side_effect = [
            {"access_token": "access", "expires_in": 100},
            {"sub": "member-id", "name": "Member"},
        ]
        account, = provider.exchange("linkedin", CONFIG, "code", "unused")
        with patch("linkedin_content.request", return_value=({}, {"x-restli-id": "urn:li:share:1"})) as create:
            self.assertEqual(provider.publish("linkedin", CONFIG, account, "A post", None), "urn:li:share:1")
        exchange, profile = request.call_args_list
        post = create.call_args
        self.assertEqual(exchange.kwargs["form"]["client_secret"], "secret")
        self.assertNotIn("code_verifier", exchange.kwargs["form"])
        self.assertEqual(profile.args[0], "https://api.linkedin.com/v2/userinfo")
        body = post.kwargs["json_body"]
        self.assertEqual(body["author"], "urn:li:person:member-id")
        self.assertEqual(body["specificContent"]["com.linkedin.ugc.ShareContent"]["shareCommentary"], {"text": "A post"})
        self.assertEqual(post.kwargs["headers"]["X-Restli-Protocol-Version"], "2.0.0")
        with self.assertRaisesRegex(ValueError, "Reconnect"):
            provider.refresh("linkedin", CONFIG, account)

    @patch("x_linkedin.request")
    def test_x_publish_rejects_media_and_reports_missing_id(self, request):
        account = {"id": "11", "access_token": "access"}
        with self.assertRaisesRegex(ValueError, "text-only"):
            provider.publish("x", CONFIG, account, "photo", "https://example.test/image.jpg")
        request.assert_not_called()
        request.side_effect = [{"data": {"id": "42"}}, {"data": {}}]
        self.assertEqual(provider.publish("x", CONFIG, account, "A post", None), "42")
        self.assertEqual(request.call_args.kwargs["json_body"], {"text": "A post"})
        with self.assertRaisesRegex(ValueError, "Check the account before retrying"):
            provider.publish("x", CONFIG, account, "Another post", None)


if __name__ == "__main__":
    unittest.main()
