import json
import os
import tempfile
import unittest
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from cryptography.fernet import Fernet

import meta
import server
from net import ProviderError
from storage import Store


class MetaOperationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = {"SOCIAL_MCP_ENCRYPTION_KEY": Fernet.generate_key().decode(), "SOCIAL_MCP_PORT": "0",
               "SOCIAL_MCP_CALLBACK_BASE": "https://example.test", "INSTAGRAM_CONFIG_ID": ""}
        for platform in ("instagram", "threads", "facebook"):
            env.update({f"{platform.upper()}_CLIENT_ID": "test", f"{platform.upper()}_CLIENT_SECRET": "test"})
        self.enterContext(patch.dict(os.environ, env))
        self.service = server.Service(Store(temp.name))
        self.addCleanup(self.service.consent.close)
        self.enterContext(patch.object(server, "service", self.service, create=True))
        for platform in ("instagram", "threads", "facebook"):
            self.service.store.save_accounts(platform, [{"id": "12", "name": "Fixture", "access_token": "token"}])
        self.image = {"kind": "image", "url": "https://media.example/image.jpg", "alt_text": "Cover"}
        self.video = {"kind": "video", "url": "https://media.example/movie.mp4"}

    async def call(self, name, **args):
        result = await server.mcp.call_tool(name, args)
        if isinstance(result, tuple):
            return result[1]
        return json.loads(result[0].text)

    async def test_carousel_draft_delivery_and_retries(self):
        for platform in ("instagram", "threads"):
            args = {"target": platform + ":12", "format": "carousel", "media": [self.video, self.image],
                    "text": "Preview", "request_key": platform}
            draft = await self.call("create_meta_media_draft", **args)
            self.assertEqual(draft["meta"]["media"], args["media"])
            self.assertEqual((await self.call("create_meta_media_draft", **args))["id"], draft["id"])
            with self.assertRaisesRegex(Exception, "different draft"):
                await self.call("create_meta_media_draft", **(args | {"media": [self.image, self.video]}))
            await self.call("publish_post", post_id=draft["id"])
            status = {"status" if platform == "threads" else "status_code": "FINISHED"}
            with patch("meta.request", side_effect=[{"id": "1"}, {"id": "2"}, status, status, {"id": "3"},
                                                    status, {"id": "4"}]) as send:
                self.assertTrue(self.service.deliver_one())
                forms = [c.kwargs["form"] for c in send.call_args_list if "form" in c.kwargs]
                self.assertEqual(forms[0], {"media_type": "VIDEO", "video_url": self.video["url"], "is_carousel_item": "true"})
                self.assertEqual(forms[1]["alt_text"], "Cover")
                self.assertEqual(forms[2]["children"], "1,2")
                self.assertEqual(forms[3], {"creation_id": "3"})
                self.assertFalse(self.service.deliver_one())
            self.assertEqual(server.get_post(draft["id"])["deliveries"][0]["provider_id"], "4")

    async def test_single_video_story_and_reel(self):
        for platform, format, media_type in [("threads", "feed", "VIDEO"), ("instagram", "story", "STORIES"),
                                             ("instagram", "reel", "REELS")]:
            draft = await self.call("create_meta_media_draft", target=platform + ":12", format=format, media=[self.video])
            server.publish_post(draft["id"])
            with patch("meta.request", side_effect=[{"id": "7"}, {"status": "FINISHED", "status_code": "FINISHED"},
                                                    {"id": "9"}]) as send:
                self.service.deliver_one()
                self.assertEqual(send.call_args_list[0].kwargs["form"]["media_type"], media_type)
                self.assertEqual(server.get_post(draft["id"])["deliveries"][0]["state"], "published")

    async def test_container_error_and_uncertain_publish(self):
        for replies, state in [([ProviderError(None, "Lost container response.")], "failed"),
                               ([{"id": "1"}, {"status_code": "FINISHED"}, ProviderError(None, "Lost receipt.")], "uncertain")]:
            draft = await self.call("create_meta_media_draft", target="instagram:12", format="reel", media=[self.video])
            server.publish_post(draft["id"])
            with patch("meta.request", side_effect=replies):
                self.service.deliver_one()
            self.assertEqual(server.get_post(draft["id"])["deliveries"][0]["state"], state)

    async def test_invalid_media_rejected_before_queueing(self):
        for target, format, items in [
            ("facebook:12", "feed", [self.image]), ("threads:12", "story", [self.video]),
            ("instagram:12", "reel", [self.image]), ("instagram:12", "carousel", [self.video]),
            ("instagram:12", "carousel", [self.video] * 21),
            ("instagram:12", "feed", [self.image | {"url": "file:///photo.jpg"}]),
            ("instagram:12", "feed", [self.video | {"alt_text": "Caption"}]),
        ]:
            with self.subTest(target=target, format=format), self.assertRaises(Exception):
                await self.call("create_meta_media_draft", target=target, format=format, media=items)
        self.assertEqual(self.service.store.recent(10), [])

    def test_optional_scopes(self):
        for platform, access, scope in [("instagram", ["comments"], "instagram_manage_comments"),
                                        ("threads", ["search", "insights"], "threads_keyword_search")]:
            link = server.connect_account(platform, access=access)["authorization_url"]
            self.assertIn(scope, parse_qs(urlsplit(link).query)["scope"][0].split(","))
            default = server.connect_account(platform)["authorization_url"]
            self.assertEqual(parse_qs(urlsplit(default).query)["scope"][0], meta.SCOPES[platform])
        with self.assertRaisesRegex(ValueError, "unavailable"):
            server.connect_account("facebook", access=["search"])

    async def test_community_reads_and_writes(self):
        data = {"data": [{"id": "210", "text": "Message", "unexpected": "omit"}],
                "paging": {"next": "https://example.invalid/?access_token=private", "cursors": {"after": "next-page"}}}
        with patch("meta_community.request", return_value=data) as send:
            page = await self.call("search_threads_posts", target="threads:12", query="robots", author_username="ava",
                                   media_type="VIDEO", after="previous")
            self.assertEqual(page, {"items": [{"id": "210", "text": "Message"}], "next_cursor": "next-page"})
            self.assertEqual(send.call_args.kwargs["query"]["author_username"], "ava")
            self.assertEqual(send.call_args.kwargs["query"]["after"], "previous")
            for target, edge in [("instagram:12", "/12/media"), ("threads:12", "/12/threads"),
                                  ("facebook:12", "/12/published_posts")]:
                await self.call("list_meta_posts", target=target)
                self.assertTrue(send.call_args.args[0].endswith(edge))
            await self.call("list_meta_comments", target="threads:12", post_id="15")
            self.assertTrue(send.call_args.args[0].endswith("/15/replies"))
            send.return_value = {"id": "33"}
            self.assertEqual(await self.call("reply_to_instagram_comment", target="instagram:12", comment_id="21",
                                             message="Thanks"), {"reply_id": "33"})
            send.return_value = {"success": True}
            await self.call("set_meta_comment_visibility", target="threads:12", comment_id="23", hidden=False)
            self.assertTrue(send.call_args.args[0].endswith("/23/manage_reply"))
            self.assertEqual(send.call_args.kwargs["form"], {"hide": "false"})
            send.return_value = {"data": [{"name": "views"}]}
            await self.call("get_threads_insights", target="threads:12")
            self.assertTrue(send.call_args.args[0].endswith("/12/threads_insights"))
            send.reset_mock()
            with self.assertRaisesRegex(Exception, "provider object ID"):
                await self.call("set_meta_comment_visibility", target="instagram:12", comment_id="../bad", hidden=True)
            send.assert_not_called()
