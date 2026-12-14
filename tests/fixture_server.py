"""Run the production stdio server against disposable accounts and provider fixtures."""
import logging
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from cryptography.fernet import Fernet

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def provider_request(url, *, method="GET", query=None, form=None, **kwargs):
    path = urlsplit(url).path
    edge = path.rsplit("/", 1)[-1]
    if method == "GET":
        if edge == "userinfo":
            return {"sub": "12", "name": "Fixture Member"}
        if edge == "71":
            return {"status": "FINISHED", "status_code": "FINISHED"}
        if edge in {"insights", "threads_insights"}:
            return {"data": [{"name": "views", "total_value": {"value": 7}}]}
        if edge in {"published_posts", "media", "threads", "comments", "replies", "keyword_search"}:
            return {"data": [{"id": "52", "text": "Fixture post"}]}
    if method == "POST":
        if edge == "ugcPosts":
            return {"id": "urn:li:share:42"}, {}
        if edge == "tweets":
            return {"data": {"id": "91"}}
        if edge in {"media", "threads"}:
            return {"id": "71"}
        if edge in {"feed", "media_publish", "threads_publish"}:
            return {"id": "92"}
        if path.endswith("/52/replies") and form == {"message": "Fixture reply"}:
            return {"id": "78"}
        if edge in {"52", "manage_reply"} and form == {"hide": "true"}:
            return {"success": True}
    if path.startswith("/rest/posts/") and method in {"POST", "DELETE"}:
        return {}
    raise AssertionError(f"Unexpected fixture request {method} {path}")


class Screen:
    """A controlled screen for checking routing and the MCP observation/action lifecycle."""
    def __init__(self, destination):
        self.destination = destination
        self.value = ""

    @staticmethod
    async def web(platform, url):
        from social_web import allowed
        if not allowed(platform, url):
            raise ValueError("Invalid fixture destination")
        return Screen(url)

    @staticmethod
    async def mobile(operation_id, surface):
        return Screen(f"{surface}/{operation_id}")

    async def inspect(self, screenshot, offset):
        return {"destination": self.destination, "value": self.value}, None

    async def act(self, action):
        if action.kind != "type":
            raise ValueError("Fixture expects a text input")
        self.value = action.text

    async def close(self):
        pass


def run():
    with tempfile.TemporaryDirectory() as data:
        os.environ.update(SOCIAL_MCP_DATA_DIR=data, SOCIAL_MCP_MEDIA_DIR=data,
                          SOCIAL_MCP_PORT="0", SOCIAL_MCP_CALLBACK_BASE="https://fixture.invalid",
                          SOCIAL_MCP_ENCRYPTION_KEY=Fernet.generate_key().decode())
        # Replace the transport before the adapters import it. No provider credentials or network required.
        import net
        with patch.object(net, "request", provider_request), patch("dotenv.load_dotenv"):
            import server
            from social_web import WebScreen
            from social_mobile import MobileScreen

            store = server.Store()
            for platform in server.ADAPTERS:
                prefix = platform.upper()
                os.environ.update({prefix + "_CLIENT_ID": "fixture", prefix + "_CLIENT_SECRET": "fixture"})
                store.save_accounts(platform, [{"id": "12", "name": "Fixture", "access_token": "fixture-token"}])
            with patch.object(WebScreen, "open", Screen.web), patch.object(MobileScreen, "open", Screen.mobile):
                logging.disable(logging.INFO)
                server.mcp.run(transport="stdio")


if __name__ == "__main__":
    run()
