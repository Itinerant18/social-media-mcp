"""A dedicated, persistent Chromium profile for each social website."""
import asyncio
import os
import re
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from social_controls import Back, Click, Drag, Press, SaveDownload, Scroll, Tap, TypeText, Upload

HOSTS = {
    "linkedin": {"www.linkedin.com", "linkedin.com", "www.learning.linkedin.com"},
    "threads": {"www.threads.com", "threads.com", "www.threads.net", "threads.net",
                "business.facebook.com", "adsmanager.facebook.com"},
    "instagram": {"www.instagram.com", "instagram.com", "accountscenter.instagram.com",
                  "business.facebook.com", "adsmanager.facebook.com"},
    "facebook": {"www.facebook.com", "facebook.com", "m.facebook.com", "messenger.com",
                 "www.messenger.com", "business.facebook.com", "adsmanager.facebook.com", "accountscenter.facebook.com"},
}


def allowed(platform, url):
    try:
        parts = urlsplit(url)
        return (parts.scheme == "https" and parts.hostname in HOSTS[platform] and parts.port in (None, 443)
                and parts.username is None and parts.password is None and "\\" not in url
                and not any(ch.isspace() or ord(ch) < 32 for ch in url))
    except ValueError:
        return False


def upload_paths(files):
    root = Path(os.getenv("SOCIAL_MCP_MEDIA_DIR") or Path(__file__).with_name("media")).resolve()
    paths = [(root / name).resolve() for name in files]
    if any(not path.is_relative_to(root) or not path.is_file() for path in paths):
        raise ValueError("Choose existing files inside SOCIAL_MCP_MEDIA_DIR.")
    return paths


class WebScreen:
    def __init__(self, platform, runtime, context):
        self.platform = platform
        self.runtime = runtime
        self.context = context
        self.chooser = None
        self.observed = None
        self.download = None

    @classmethod
    async def open(cls, platform, url):
        if not allowed(platform, url):
            raise ValueError("Choose an HTTPS URL on the operation's platform.")
        from playwright.async_api import Error, async_playwright

        runtime = await async_playwright().start()
        profile = Path(os.getenv("SOCIAL_MCP_DATA_DIR") or Path.home() / ".social-mcp") / "browser" / platform
        context = None
        try:
            profile.mkdir(mode=0o700, parents=True, exist_ok=True)
            executable = os.getenv("CHROME_PATH")
            context = await runtime.chromium.launch_persistent_context(
                str(profile), executable_path=executable, channel=None if executable else "chrome",
                headless=False, accept_downloads=True, viewport={"width": 1280, "height": 850})
            screen = cls(platform, runtime, context)
            page = await context.new_page()
            screen.page = page
            screen._listen(page)
            context.on("page", screen._listen)
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            return screen
        except BaseException as exc:
            try:
                if context:
                    await context.close()
            finally:
                await runtime.stop()
            if isinstance(exc, Error):
                raise ValueError("Could not open the platform. Check Chrome or CHROME_PATH, connectivity and whether another SocialKit session is using this profile.") from None
            raise

    def _listen(self, page):
        self.page = page
        self.chooser = None
        self.download = None
        page.set_default_timeout(5000)
        page.on("filechooser", lambda chooser: self._file_chooser(page, chooser))
        page.on("download", lambda download: self._download(page, download))
        page.on("framenavigated", lambda frame: self._navigated(page, frame))

    def _navigated(self, page, frame):
        if page == self.page and frame == page.main_frame:
            self.chooser = None
            self.observed = None

    def _file_chooser(self, page, chooser):
        if page == self.page:
            self.chooser = chooser

    def _download(self, page, download):
        if page == self.page and allowed(self.platform, page.url):
            self.download = download

    def _check(self):
        if self.page.is_closed():
            remaining = self.context.pages
            if not remaining:
                raise ValueError("The browser was closed. Close this session and reopen the operation.")
            self.page = remaining[-1]
            self.chooser = None
        if not allowed(self.platform, self.page.url):
            raise ValueError("The browser left the social platform. Complete this step in the browser and return to the platform before inspecting or acting.")

    async def inspect(self, screenshot, offset):
        self._check()
        page = self.page
        current_url = page.url
        tree = await page.locator("body").aria_snapshot(timeout=5000)
        picture = await page.screenshot(type="png", scale="css") if screenshot else None
        self._check()
        if page != self.page or page.url != current_url:
            raise ValueError("The page changed. Inspect the current screen again.")
        self.observed = (page, current_url)
        url = urlsplit(page.url)
        end = offset + 24000
        return {"page": url.netloc + url.path, "screen": tree[offset:end], "next_offset": end if end < len(tree) else None,
                "viewport": page.viewport_size, "file_chooser": self.chooser is not None,
                "pending_download": self.download.suggested_filename if self.download else None}, picture

    async def act(self, action):
        self._check()
        page = self.page
        if self.observed != (page, page.url):
            raise ValueError("The page changed. Inspect the current screen before acting.")
        size = page.viewport_size
        if isinstance(action, Click):
            control = (page.get_by_role(action.role, name=action.name, exact=True) if action.role
                       else page.get_by_text(action.name, exact=True))
            await control.click()
        elif isinstance(action, Tap):
            await page.mouse.click(*action.point.pixels(size), delay=action.hold_ms)
        elif isinstance(action, Drag):
            x, y = action.start.pixels(size)
            end_x, end_y = action.end.pixels(size)
            await page.mouse.move(x, y)
            await page.mouse.down()
            try:
                for step in range(1, 11):
                    await asyncio.sleep(action.duration_ms / 10000)
                    await page.mouse.move(x + (end_x - x) * step / 10, y + (end_y - y) * step / 10)
            finally:
                await page.mouse.up()
        elif isinstance(action, Scroll):
            await page.mouse.wheel(0, int(size["height"] * 0.8) * (1 if action.direction == "down" else -1))
        elif isinstance(action, TypeText):
            focused = page.locator(":focus")
            if not await focused.count() or not await focused.is_editable():
                raise ValueError("Focus the desired editable control first.")
            if await focused.get_attribute("type") == "password":
                raise ValueError("Enter your password in the browser.")
            await page.keyboard.insert_text(action.text)
        elif isinstance(action, Press):
            key = "ControlOrMeta+a" if action.key == "SelectAll" else action.key
            await page.keyboard.press(key)
        elif isinstance(action, Upload):
            files = upload_paths(action.files)
            if self.chooser:
                chooser, self.chooser = self.chooser, None
                await chooser.set_files(files)
            else:
                control = page.locator('input[type="file"]')
                if await control.count() != 1:
                    raise ValueError("Click the intended upload control to open its file chooser first.")
                await control.set_input_files(files)
        elif isinstance(action, Back):
            await page.go_back(wait_until="domcontentloaded")
        elif isinstance(action, SaveDownload):
            if not self.download:
                raise ValueError("Start the requested download on the platform and inspect the screen first.")
            directory = Path(os.getenv("SOCIAL_MCP_DATA_DIR") or Path.home() / ".social-mcp") / "downloads"
            directory.mkdir(parents=True, exist_ok=True, mode=0o700)
            suffix = Path(self.download.suggested_filename).suffix
            path = directory / (uuid.uuid4().hex + (suffix if re.fullmatch(r"\.[a-zA-Z0-9]{1,12}", suffix) else ""))
            await self.download.save_as(path)
            self.download = None
            return {"saved_file": str(path.resolve())}

    async def close(self):
        try:
            await self.context.close()
        finally:
            await self.runtime.stop()
