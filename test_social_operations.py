import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import server
from social_catalog import OPERATIONS, RETIRED, SHORTCUTS, search
from social_web import allowed, upload_paths


class CatalogTests(unittest.TestCase):
    def test_paging_and_routes(self):
        self.assertLessEqual(RETIRED.keys() | SHORTCUTS.keys(), OPERATIONS.keys())
        for platform in ("linkedin", "instagram", "facebook", "threads"):
            result = search(platform, "", 0, 7)
            matches = result["operations"].copy()
            while result["next_offset"] is not None:
                result = search(platform, "", result["next_offset"], 7)
                matches.extend(result["operations"])
            self.assertEqual(len({r["id"] for r in matches}), result["total"])
            for row in matches:
                if "web" in row["surfaces"]:
                    self.assertTrue(allowed(platform, row["start_url"]))
        for term in ("poll", "emoji slider", "vanish mode", "Edits", "Live Shopping"):
            self.assertGreater(search("instagram", term, 0, 5)["total"], 0)
        self.assertEqual(search("facebook", "Easy Apply", 0, 5)["total"], 0)

    def test_platform_and_upload_boundaries(self):
        for url in ("https://www.linkedin.com.example.org", "http://www.linkedin.com/",
                    "https://user@www.linkedin.com/", "https://www.linkedin.com:8080/", "file:///x"):
            self.assertFalse(allowed("linkedin", url))
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"SOCIAL_MCP_MEDIA_DIR": temp}):
            with self.assertRaises(ValueError):
                upload_paths([server.__file__])


class AgentTests(unittest.IsolatedAsyncioTestCase):
    async def test_discovery_and_unavailable_routes_over_stdio(self):
        with tempfile.TemporaryDirectory() as data:
            params = StdioServerParameters(command=sys.executable, args=[server.__file__],
                                          env={"SOCIAL_MCP_DATA_DIR": data, "SOCIAL_MCP_APPIUM_URL": ""})
            async with stdio_client(params) as (read, write), ClientSession(read, write) as client:
                await client.initialize()
                tools = {t.name for t in (await client.list_tools()).tools}
                self.assertTrue({"list_social_capabilities", "open_social_operation", "inspect_social_operation",
                                 "act_on_social_operation", "close_social_operation", "list_meta_posts",
                                 "create_meta_media_draft", "search_threads_posts"} <= tools)
                for platform, keyword in (("linkedin", "InMail"), ("facebook", "Marketplace"),
                                          ("threads", "fediverse"), ("instagram", "stories")):
                    result = await client.call_tool("list_social_capabilities", {"platform": platform, "query": keyword})
                    self.assertGreater(result.structuredContent["total"], 0)
                for operation, surface, message in [
                    ("instagram.content.live_shopping", "web", "retired"),
                    ("facebook.community.dating", "web", "listed surfaces"),
                    ("instagram.stories.stickers", "android", "SOCIAL_MCP_APPIUM_URL"),
                    ("bogus", "web", "operation ID"),
                ]:
                    result = await client.call_tool("open_social_operation", {"operation_id": operation, "surface": surface})
                    self.assertTrue(result.isError)
                    self.assertIn(message, result.content[0].text)

    async def test_mobile_sessions_through_stdio_and_appium_protocol(self):
        state = {}
        commands = []

        class Device(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def respond(self, value):
                data = json.dumps({"value": value}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                if self.path.endswith("/source"):
                    self.respond('<hierarchy><button name="Like" bounds="[0,0][5,5]"/></hierarchy>')
                elif self.path.endswith("/window/rect"):
                    self.respond({"width": 400, "height": 800, "x": 0, "y": 0})
                else:
                    self.send_error(404)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                commands.append((self.path, body))
                if self.path == "/session":
                    self.respond({"sessionId": "fixture", "capabilities": body["capabilities"]["alwaysMatch"]})
                elif self.path.endswith("/execute/sync"):
                    script = body["script"]
                    if script == "mobile: activateApp":
                        state["app"] = body["args"][0]["appId"]
                        self.respond(None)
                    elif script == "mobile: getCurrentPackage":
                        self.respond(state["app"])
                    elif script == "mobile: activeAppInfo":
                        self.respond({"bundleId": state["app"]})
                    else:
                        self.send_error(404)
                elif self.path.endswith("/actions"):
                    self.respond(None)
                else:
                    self.send_error(404)

            def do_DELETE(self):
                self.respond(None)

        device = ThreadingHTTPServer(("127.0.0.1", 0), Device)
        threading.Thread(target=device.serve_forever, daemon=True).start()
        self.addCleanup(device.server_close)
        self.addCleanup(device.shutdown)
        with tempfile.TemporaryDirectory() as data:
            params = StdioServerParameters(command=sys.executable, args=[server.__file__],
                                          env={"SOCIAL_MCP_DATA_DIR": data,
                                               "SOCIAL_MCP_APPIUM_URL": f"http://127.0.0.1:{device.server_port}"})
            async with stdio_client(params) as (read, write), ClientSession(read, write) as client:
                await client.initialize()
                for surface, app in [("android", "com.instagram.android"), ("ios", "com.burbn.instagram")]:
                    result = await client.call_tool("open_social_operation", {"operation_id": "instagram.stories.stickers",
                                                                               "surface": surface})
                    self.assertFalse(result.isError, result.content)
                    session = {"session_id": result.structuredContent["session_id"]}
                    observation = await client.call_tool("inspect_social_operation", session)
                    state_info = json.loads(observation.content[0].text)
                    self.assertEqual(state_info["app_id"], app)
                    self.assertEqual(state_info["controls"][0]["name"], "Like")
                    action = {**session, "observation_id": state_info["observation_id"],
                              "action": {"kind": "tap", "point": {"x": 0.5, "y": 0.5}}}
                    result = await client.call_tool("act_on_social_operation", action)
                    self.assertEqual(result.structuredContent["status"], "input_sent")
                    self.assertTrue((await client.call_tool("act_on_social_operation", action)).isError)
                    state["app"] = "another.app"
                    self.assertTrue((await client.call_tool("inspect_social_operation", session)).isError)
                    self.assertFalse((await client.call_tool("close_social_operation", session)).isError)
                    self.assertTrue((await client.call_tool("inspect_social_operation", session)).isError)
        self.assertEqual(sum(path.endswith("/actions") for path, _ in commands), 2)

    @unittest.skipUnless(os.getenv("SOCIAL_MCP_TEST_CHROME"), "Set SOCIAL_MCP_TEST_CHROME to a Chrome executable")
    async def test_real_browser_form_through_mcp(self):
        from playwright.async_api import BrowserType

        launch = BrowserType.launch_persistent_context
        async def fixture_launch(browser, *args, **kwargs):
            kwargs.update(headless=True, args=["--disable-background-networking"])
            context = await launch(browser, *args, **kwargs)
            html = """<label>Headline<input></label><input type=file><button
                onclick="document.querySelector('output').textContent=document.querySelector('input').value">Save</button>
                <output></output><a href="data:text/plain,fixture" download="export.txt">Download</a>"""
            await context.route("**/*", lambda route: route.fulfill(content_type="text/html", body=html))
            return context

        # MCP returns (content, structured data) for dict results, or content blocks for mixed media.
        call = server.mcp.call_tool
        with tempfile.TemporaryDirectory() as data, patch.dict(os.environ, {
                "SOCIAL_MCP_DATA_DIR": data, "CHROME_PATH": os.environ["SOCIAL_MCP_TEST_CHROME"],
                "SOCIAL_MCP_MEDIA_DIR": data}), patch.object(BrowserType, "launch_persistent_context", fixture_launch):
            Path(data, "upload.txt").write_text("fixture")
            result = await call("open_social_operation", {"operation_id": "linkedin.profile.edit"})
            session = {"session_id": result[1]["session_id"]}
            try:
                async def inspect():
                    result = await call("inspect_social_operation", {**session, "screenshot": True})
                    self.assertEqual(result[1].type, "image")
                    return json.loads(result[0].text)

                async def act(action):
                    state = await inspect()
                    return await call("act_on_social_operation", {**session, "observation_id": state["observation_id"],
                                                                  "action": action})

                await act({"kind": "click", "role": "textbox", "name": "Headline"})
                await act({"kind": "type", "text": "Fixture headline"})
                await act({"kind": "upload", "files": ["upload.txt"]})
                await act({"kind": "click", "role": "button", "name": "Save"})
                self.assertIn("Fixture headline", (await inspect())["screen"])
                await act({"kind": "click", "role": "link", "name": "Download"})
                saved = await act({"kind": "save_download"})
                self.assertEqual(Path(saved[1]["saved_file"]).read_text(), "fixture")
            finally:
                await call("close_social_operation", session)
