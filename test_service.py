import os
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import urlopen

from cryptography.fernet import Fernet
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import server
from net import ProviderError
from storage import Store


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        settings = patch.dict(os.environ, {"SOCIAL_MCP_DATA_DIR": directory.name,
                              "SOCIAL_MCP_ENCRYPTION_KEY": Fernet.generate_key().decode(),
                              "SOCIAL_MCP_PORT": "0", "SOCIAL_MCP_CALLBACK_BASE": "https://consent.example",
                              "X_CLIENT_ID": "test-client", "X_CLIENT_SECRET": "test-secret"})
        settings.start()
        self.addCleanup(settings.stop)
        self.store = Store()
        self.service = server.Service(self.store)
        self.addCleanup(self.service.consent.close)
        self.account = {"id": "a", "name": "A", "access_token": "fixture-access-token", "expires_at": None}
        self.store.save_accounts("x", [self.account])
        binding = patch.object(server, "service", self.service, create=True)
        binding.start()
        self.addCleanup(binding.stop)

    def test_consent_http_callback_state_and_vault(self):
        consent = self.service.consent
        auth = server.connect_account("x")
        state = parse_qs(urlsplit(auth["authorization_url"]).query)["state"][0]
        params = {"state": [state], "code": ["fixture"]}
        self.assertEqual(consent.complete("/oauth/callback/facebook", params)[0], 400)
        url = f"http://127.0.0.1:{consent.listener.server_port}/oauth/callback/x?" + urlencode(params, doseq=True)
        account = dict(self.account, id="b")
        with patch.object(server.ADAPTERS["x"], "exchange", return_value=[account]) as exchange:
            with urlopen(url, timeout=5) as response:
                self.assertEqual(response.status, 200)
            self.assertEqual(consent.complete("/oauth/callback/x", params)[0], 400)
            exchange.assert_called_once()
        self.assertEqual([a["target"] for a in server.list_accounts()], ["x:a", "x:b"])
        self.assertNotIn(b"fixture-access-token", self.store.file.read_bytes())
        self.assertNotIn("access_token", str(server.list_accounts()))
        self.assertTrue(server.disconnect_account("x:b")["removed"])

    def test_scheduled_cancel_and_timezone(self):
        post = server.create_draft(["x:a"], "hello")["id"]
        with self.assertRaises(ValueError):
            server.schedule_post(post, "2035-01-01T12:00:00")
        server.schedule_post(post, "2099-01-01T12:00:00+05:30")
        self.assertIsNone(self.store.claim())
        self.assertEqual(server.cancel_post(post)["deliveries"][0]["state"], "canceled")
        server.publish_post(post)
        self.assertIsNone(self.store.claim())

    def test_desktop_connection_can_restart_before_completing(self):
        def browser(start_url):
            url = urlsplit(start_url)
            conn = HTTPConnection(url.hostname, url.port, timeout=3)
            self.addCleanup(conn.close)
            states = []
            for _ in range(2):
                conn.request("GET", url.path)
                response = conn.getresponse()
                self.assertEqual(response.status, 302)
                location = urlsplit(response.getheader("Location"))
                states.append(parse_qs(location.query)["state"][0])
                response.read()
            self.assertNotEqual(*states)
            conn.request("GET", "/oauth/callback/x?" + urlencode({"state": states[-1], "code": "fixture"}))
            response = conn.getresponse()
            self.assertEqual(response.status, 200)
            self.assertIn(b"Connected", response.read())
            return True

        with patch("oauth_flow.webbrowser.open", side_effect=browser), patch.object(
                server.ADAPTERS["x"], "exchange", return_value=[dict(self.account, id="desktop")]):
            self.service.consent.connect_in_browser("x")
        self.assertIn("x:desktop", [account["target"] for account in self.store.accounts()])

    def test_concurrent_delivery_and_retry_keys(self):
        post = server.create_draft(["x:a"], "hello", request_key="1")["id"]
        self.assertEqual(server.create_draft(["x:a"], "hello", request_key="1")["id"], post)
        with self.assertRaises(ValueError):
            server.create_draft(["x:a"], "different", request_key="1")
        server.publish_post(post)
        with patch.object(server.ADAPTERS["x"], "publish", return_value="receipt-1") as publish:
            with ThreadPoolExecutor(4) as pool:
                results = list(pool.map(lambda _: self.service.deliver_one(), range(4)))
            self.assertEqual(results.count(True), 1)
            publish.assert_called_once()
        self.assertEqual(server.publish_post(post)["deliveries"][0]["provider_id"], "receipt-1")
        self.assertIsNone(self.store.claim())

    def test_ambiguous_response_and_known_rejection(self):
        self.store.save_accounts("x", [dict(self.account, id="b")])
        post = server.create_draft(["x:a", "x:b"], "hello")["id"]
        server.publish_post(post)
        with patch.object(server.ADAPTERS["x"], "publish", side_effect=[
                ProviderError(None, "Response lost."), ProviderError(403, "Check permissions.")]):
            self.service.deliver_one()
            self.service.deliver_one()
        items = Store().post(post)["deliveries"]
        self.assertEqual([r["state"] for r in items], ["uncertain", "failed"])
        self.assertFalse(self.service.deliver_one())


class StdioTests(unittest.IsolatedAsyncioTestCase):
    async def test_agent_discovers_and_calls_tools(self):
        with tempfile.TemporaryDirectory() as data:
            args = StdioServerParameters(command=sys.executable, args=[str(Path(server.__file__).resolve())],
                                         env={"SOCIAL_MCP_DATA_DIR": data})
            async with stdio_client(args) as (read, write), ClientSession(read, write) as client:
                await client.initialize()
                tools = await client.list_tools()
                self.assertIn("create_linkedin_draft", {tool.name for tool in tools.tools})
                result = await client.call_tool("list_platforms", {})
                self.assertFalse(result.isError)
                for platform in server.ADAPTERS:
                    self.assertIn(platform, str(result.content))
                self.assertFalse((await client.call_tool("list_accounts", {})).isError)
                bad = await client.call_tool("get_post", {"post_id": "missing"})
                self.assertTrue(bad.isError)
