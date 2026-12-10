import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cryptography.fernet import Fernet

import server
from net import ProviderError
from storage import Store


class LinkedInWorkflows(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.media = Path(temp.name) / "media"
        self.media.mkdir()
        env = patch.dict(os.environ, {"SOCIAL_MCP_ENCRYPTION_KEY": Fernet.generate_key().decode(),
                                     "SOCIAL_MCP_MEDIA_DIR": str(self.media), "LINKEDIN_CLIENT_ID": "test",
                                     "LINKEDIN_CLIENT_SECRET": "test"})
        env.start()
        self.addCleanup(env.stop)
        self.svc = server.Service(Store(temp.name))
        self.svc.store.save_accounts("linkedin", [{"id": "abc", "name": "Example", "access_token": "fixture"}])
        binding = patch.object(server, "service", self.svc, create=True)
        binding.start()
        self.addCleanup(binding.stop)
        self.target = "linkedin:abc"

    def deliver(self, post):
        server.publish_post(post["id"])
        self.assertTrue(self.svc.deliver_one())
        return server.get_post(post["id"])["deliveries"][0]

    def test_article_share_and_management(self):
        draft = server.create_linkedin_draft(self.target, "Read this", "CONNECTIONS",
                                             article_url="https://example.com/article", title="Example")
        with patch("linkedin_content.request", return_value=({}, {"X-RestLi-Id": "urn:li:share:123"})) as send:
            self.assertEqual(self.deliver(draft)["provider_id"], "urn:li:share:123")
            body = send.call_args.kwargs["json_body"]
            self.assertEqual(body["visibility"]["com.linkedin.ugc.MemberNetworkVisibility"], "CONNECTIONS")
            share = body["specificContent"]["com.linkedin.ugc.ShareContent"]
            self.assertEqual(share["shareMediaCategory"], "ARTICLE")
            self.assertEqual(share["media"][0]["originalUrl"], "https://example.com/article")
            server.linkedin_edit_post(draft["id"], self.target, "New #text")
            self.assertEqual(send.call_args.kwargs["json_body"]["patch"]["$set"]["commentary"], r"New \#text")
            self.assertTrue(send.call_args.args[0].endswith("urn%3Ali%3Ashare%3A123"))
            server.linkedin_delete_post(draft["id"], self.target)
            self.assertEqual(send.call_args.kwargs["method"], "DELETE")
            server.linkedin_delete_post(draft["id"], self.target)
            self.assertEqual(send.call_count, 3)
        self.assertEqual(server.get_post(draft["id"])["deliveries"][0]["state"], "deleted")

    def test_reshare_and_uncertain_edit(self):
        draft = server.create_linkedin_draft(self.target, reshare_urn="urn:li:ugcPost:123")
        with patch("linkedin_content.request", return_value=({"id": "urn:li:share:124"}, {})) as send:
            self.deliver(draft)
            self.assertEqual(send.call_args.kwargs["json_body"]["responseContext"], {"parent": "urn:li:ugcPost:123"})
            send.side_effect = ProviderError(None, "Lost response")
            server.linkedin_edit_post(draft["id"], self.target, "Revision")
        self.assertEqual(server.get_post(draft["id"])["deliveries"][0]["state"], "edit_uncertain")

    def test_image_is_snapshotted_and_deduplicated(self):
        filename = self.media / "picture.png"
        filename.write_bytes(b"\x89PNG\r\n\x1a\nfixture")
        draft = server.create_linkedin_draft(self.target, "Picture", image_file="picture.png", request_key="image-1")
        data = filename.read_bytes()
        filename.write_bytes(data + b"different")
        with self.assertRaisesRegex(ValueError, "different draft"):
            server.create_linkedin_draft(self.target, "Picture", image_file="picture.png", request_key="image-1")
        filename.unlink()
        register = {"value": {"asset": "urn:li:digitalmediaAsset:1", "uploadMechanism": {
            "com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest": {"uploadUrl": "https://api.linkedin.com/mediaUpload/test"}}}}
        with patch("linkedin_content.request", side_effect=[register, {}, ({"id": "urn:li:share:1"}, {})]) as send:
            self.assertEqual(self.deliver(draft)["state"], "published")
            registration, upload, create = send.call_args_list
            self.assertEqual(registration.kwargs["json_body"]["registerUploadRequest"]["owner"], "urn:li:person:abc")
            self.assertEqual(upload.kwargs["binary_body"], data)
            self.assertEqual(create.kwargs["json_body"]["specificContent"]["com.linkedin.ugc.ShareContent"]["shareMediaCategory"], "IMAGE")

    def test_input_boundaries(self):
        for kwargs in ({"image_file": "../social.sqlite3"}, {"article_url": "file:///temp/example"},
                       {"text": "x" * 3001}, {"reshare_urn": "guess"},
                       {"article_url": "https://example.com", "reshare_urn": "urn:li:share:1"}):
            with self.subTest(kwargs=list(kwargs)), self.assertRaises(ValueError):
                server.create_linkedin_draft(self.target, **kwargs)
        with self.assertRaisesRegex(ValueError, "published"):
            server.linkedin_delete_post("missing", self.target)
