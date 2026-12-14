"""Exercise SocialKit through a real MCP client. Run: python -m unittest -v test_mcp_features"""
import asyncio
import json
import os
import sys
import tempfile
import tomllib
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent
PLATFORMS = {"linkedin", "instagram", "threads", "facebook", "x"}


class FeatureTests(unittest.IsolatedAsyncioTestCase):
    async def call(self, name, **args):
        result = await self.client.call_tool(name, args)
        self.assertFalse(result.isError, f"{name}: {result.content}")
        self.called.add(name)
        if result.structuredContent is None:
            return json.loads(result.content[0].text)
        if set(result.structuredContent) == {"result"}:
            return result.structuredContent["result"]
        return result.structuredContent

    async def test_all_socialkit_tools_over_stdio(self):
        params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "tests" / "fixture_server.py")])
        async with stdio_client(params) as (read, write), ClientSession(read, write) as self.client:
            await self.client.initialize()
            self.called = set()
            advertised = set()
            cursor = None
            while True:
                page = await self.client.list_tools(cursor=cursor)
                advertised.update(tool.name for tool in page.tools)
                cursor = page.nextCursor
                if not cursor:
                    break
            for scenario in (self.accounts, self.publication, self.community, self.catalog, self.disconnect):
                with self.subTest(workflow=scenario.__name__):
                    await scenario()
            self.assertSetEqual(self.called, advertised, "Each advertised tool needs a successful MCP scenario")

    async def accounts(self):
        platforms = await self.call("list_platforms")
        self.assertEqual({r["platform"] for r in platforms if r["app_configured"]}, PLATFORMS)
        accounts = await self.call("list_accounts")
        self.assertEqual({r["target"] for r in accounts}, {p + ":12" for p in PLATFORMS})
        for platform in sorted(PLATFORMS):
            consent = await self.call("connect_account", platform=platform)
            params = parse_qs(urlsplit(consent["authorization_url"]).query)
            self.assertEqual(params["redirect_uri"], [f"https://fixture.invalid/oauth/callback/{platform}"])
            self.assertTrue(params["state"][0])
        member = await self.call("linkedin_member_profile", target="linkedin:12")
        self.assertEqual(member["sub"], "12")

    async def publication(self):
        draft = await self.call("create_draft", targets=["facebook:12", "x:12"], text="Fixture")
        linkedin = await self.call("create_linkedin_draft", target="linkedin:12", text="Fixture",
                                   article_url="https://fixture.invalid/article")
        drafts = [(draft, {"facebook:12": "92", "x:12": "91"}),
                  (linkedin, {"linkedin:12": "urn:li:share:42"})]
        for platform, format in [("instagram", "reel"), ("threads", "feed")]:
            target = platform + ":12"
            media = await self.call("create_meta_media_draft", target=target, format=format,
                                    media=[{"kind": "video", "url": "https://fixture.invalid/video.mp4"}])
            drafts.append((media, {target: "92"}))
        for post, receipts in drafts:
            await self.call("publish_post", post_id=post["id"])
            async with asyncio.timeout(15):
                while True:
                    deliveries = (await self.call("get_post", post_id=post["id"]))["deliveries"]
                    if all(row["state"] not in {"queued", "sending"} for row in deliveries):
                        break
                    await asyncio.sleep(0.05)
            self.assertEqual({r["target"]: r["provider_id"] for r in deliveries if r["state"] == "published"}, receipts)
        args = {"post_id": linkedin["id"], "target": "linkedin:12"}
        edit = await self.call("linkedin_edit_post", **args, text="Updated fixture")
        self.assertIn("Updated fixture", edit["detail"])
        deleted = await self.call("linkedin_delete_post", **args)
        self.assertEqual(deleted["state"], "deleted")
        post = await self.call("create_draft", targets=["facebook:12"], text="Scheduled")
        due = datetime.now(timezone.utc) + timedelta(days=1)
        scheduled = await self.call("schedule_post", post_id=post["id"], scheduled_at=due.isoformat())
        self.assertEqual(scheduled["due"], due.timestamp())
        self.assertEqual(scheduled["deliveries"][0]["state"], "queued")
        await self.call("cancel_post", post_id=post["id"])
        recent = {r["id"]: r for r in await self.call("list_posts")}
        self.assertEqual(recent[post["id"]]["deliveries"][0]["state"], "canceled")
        self.assertEqual(recent[linkedin["id"]]["deliveries"][0]["state"], "deleted")

    async def community(self):
        for platform in ("threads", "instagram", "facebook"):
            posts = await self.call("list_meta_posts", target=platform + ":12")
            self.assertEqual(posts["items"][0]["id"], "52")
        search = await self.call("search_threads_posts", target="threads:12", query="Fixture")
        self.assertEqual(search["items"][0]["text"], "Fixture post")
        for args in ({}, {"post_id": "52"}):
            metrics = await self.call("get_threads_insights", target="threads:12", **args)
            self.assertEqual(metrics["metrics"][0]["total_value"]["value"], 7)
        for platform in ("threads", "instagram"):
            target = platform + ":12"
            comments = await self.call("list_meta_comments", target=target, post_id="92")
            self.assertEqual(comments["items"][0]["id"], "52")
            hidden = await self.call("set_meta_comment_visibility", target=target, comment_id="52", hidden=True)
            self.assertTrue(hidden["hidden"])
        reply = await self.call("reply_to_instagram_comment", target="instagram:12",
                                comment_id="52", message="Fixture reply")
        self.assertEqual(reply["reply_id"], "78")

    async def catalog(self):
        with (ROOT / "social_capabilities.toml").open("rb") as source:
            inventory = tomllib.load(source)
        expected = {f"{platform}.{group}.{key}" for platform, groups in inventory.items()
                    for group, entries in groups.items() for key in entries if key != "url"}
        seen = set()
        offset = 0
        routes = retired = 0
        while offset is not None:
            page = await self.call("list_social_capabilities", limit=25, offset=offset)
            self.assertEqual(page["total"], len(expected))
            for entry in page["operations"]:
                key = entry["id"]
                self.assertNotIn(key, seen)
                seen.add(key)
                if entry["availability"] == "retired":
                    with self.subTest(operation=key):
                        self.assertEqual(entry["surfaces"], [])
                        result = await self.client.call_tool("open_social_operation", {"operation_id": key})
                        self.assertTrue(result.isError)
                        self.assertIn(entry["reason"], result.content[0].text)
                        retired += 1
                    continue
                self.assertTrue(entry["surfaces"], key)
                for surface in entry["surfaces"]:
                    with self.subTest(operation=key, surface=surface):
                        await self.route(entry, surface)
                        routes += 1
            following = page["next_offset"]
            self.assertTrue(following is None or following == offset + len(page["operations"]) and following > offset)
            offset = following
        self.assertSetEqual(seen, expected)
        print(f"Catalog fixture coverage: {len(seen)} entries, {routes} surface routes, {retired} retired responses.")

    async def route(self, entry, surface):
        key = entry["id"]
        opened = await self.call("open_social_operation", operation_id=key, surface=surface)
        session = {"session_id": opened["session_id"]}
        try:
            before = await self.call("inspect_social_operation", **session)
            self.assertEqual((before["operation_id"], before["surface"]), (key, surface))
            destination = entry["start_url"] if surface == "web" else f"{surface}/{key}"
            self.assertEqual(before["destination"], destination)
            self.assertEqual(before["value"], "")
            await self.call("act_on_social_operation", **session, observation_id=before["observation_id"],
                            action={"kind": "type", "text": key})
            after = await self.call("inspect_social_operation", **session)
            self.assertEqual(after["value"], key)
        finally:
            closed = await self.call("close_social_operation", **session)
            self.assertTrue(closed["closed"])

    async def disconnect(self):
        removed = await self.call("disconnect_account", target="linkedin:12")
        self.assertTrue(removed["removed"])
        self.assertNotIn("linkedin:12", [row["target"] for row in await self.call("list_accounts")])


class LiveFeatureTests(unittest.IsolatedAsyncioTestCase):
    @unittest.skipUnless(os.getenv("SOCIAL_MCP_TEST_WORKSPACE") == "1", "Optional LinkedIn workspace check")
    async def test_combined_workspace(self):
        """Check the plugin's prefixed tools and forward calls to both upstream servers."""
        with tempfile.TemporaryDirectory() as data:
            params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "linkedin_workspace.py")],
                                          env={"SOCIAL_MCP_DATA_DIR": data})
            async with stdio_client(params) as (read, write), ClientSession(read, write) as client:
                await client.initialize()
                names = {tool.name for tool in (await client.list_tools()).tools}
                offset = 0
                while offset is not None:
                    response = await client.call_tool("social_list_social_capabilities", {"offset": offset, "limit": 100})
                    self.assertFalse(response.isError)
                    page = response.structuredContent
                    for entry in page["operations"]:
                        with self.subTest(operation=entry["id"]):
                            self.assertFalse(set(entry.get("optional_workspace_tools", [])) - names)
                    offset = page["next_offset"]
                self.assertIn("browser_get_session_status", names)
                status = await client.call_tool("browser_get_session_status", {})
                self.assertFalse(status.isError, "The optional LinkedIn server failed its session status call.")
                self.assertTrue(status.content)

    @unittest.skipUnless(os.getenv("SOCIAL_MCP_LIVE_CASES"), "Live provider cases require SOCIAL_MCP_LIVE_CASES")
    async def test_provider_workflows(self):
        """Run operator-selected scenarios against visible controls on a real browser or device."""
        cases = json.loads(Path(os.environ["SOCIAL_MCP_LIVE_CASES"]).read_text(encoding="utf-8-sig"))
        self.assertIsInstance(cases, list)
        self.assertTrue(cases, "Provide at least one live case.")
        with tempfile.TemporaryDirectory() as data:
            # Isolate the worker queue and browser profile from production drafts and logins.
            env = {k: os.environ[k] for k in ("CHROME_PATH", "DISPLAY", "WAYLAND_DISPLAY", "XDG_RUNTIME_DIR",
                                               "SOCIAL_MCP_APPIUM_URL", "SOCIAL_MCP_DEVICE_UDID") if k in os.environ}
            env["SOCIAL_MCP_DATA_DIR"] = data
            params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "server.py")], env=env)
            async with stdio_client(params) as (read, write), ClientSession(read, write) as client:
                await client.initialize()
                for case in cases:
                    with self.subTest(operation=case["operation_id"], surface=case["surface"]):
                        await self.live_case(client, case)

    async def live_case(self, client, case):
        async def call(name, args):
            result = await client.call_tool(name, args)
            self.assertFalse(result.isError, f"{name}: {result.content[0].text if result.isError else ''}")
            return result.structuredContent or json.loads(result.content[0].text)

        async def wait_for_control(expected):
            loop = asyncio.get_running_loop()
            deadline = loop.time() + wait_seconds
            while True:
                offset = 0
                while offset is not None:
                    state = await call("inspect_social_operation", {**session, "offset": offset})
                    # Match only app content, so a match on the operation ID cannot pass a case.
                    visible = state.get("screen", "") or json.dumps(state.get("controls", []), ensure_ascii=False)
                    if expected.casefold() in visible.casefold():
                        return state["observation_id"]
                    offset = state.get("next_offset")
                    if loop.time() >= deadline:
                        self.fail(f"Expected visible control or text {expected!r} within {wait_seconds}s")
                await asyncio.sleep(0.5)

        steps = case["steps"]
        self.assertIsInstance(steps, list)
        self.assertTrue(steps and "action" not in steps[-1], "End with an observation of the expected outcome.")
        for step in steps:
            self.assertTrue(isinstance(step["expect"], str) and step["expect"].strip())
        wait_seconds = case.get("wait_seconds", 30)
        self.assertTrue(0 < wait_seconds <= 600)
        opened = await call("open_social_operation", {k: case[k] for k in ("operation_id", "surface", "target_url") if k in case})
        session = {"session_id": opened["session_id"]}
        try:
            for step in steps:
                observation = await wait_for_control(step["expect"])
                if "action" in step:
                    await call("act_on_social_operation", {**session, "observation_id": observation, "action": step["action"]})
        finally:
            await call("close_social_operation", session)
