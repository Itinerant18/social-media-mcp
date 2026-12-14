"""Operate an installed social app on the owner's configured Appium device."""
import asyncio
import os
from urllib.parse import urlsplit
from xml.etree import ElementTree

from social_controls import Back, Click, Drag, Press, SaveDownload, Scroll, Tap, TypeText, Upload

APPS = {
    "linkedin": ("com.linkedin.android", "com.linkedin.LinkedIn"),
    "threads": ("com.instagram.barcelona", "com.burbn.barcelona"),
    "instagram": ("com.instagram.android", "com.burbn.instagram"),
    "facebook": ("com.facebook.katana", "com.facebook.Facebook"),
    "messenger": ("com.facebook.orca", "com.facebook.Messenger"),
    "edits": ("com.instagram.basel", "com.burbn.basel"),
}


class MobileScreen:
    def __init__(self, driver, surface, app_id):
        self.driver = driver
        self.surface = surface
        self.app_id = app_id

    @classmethod
    def _connect(cls, operation_id, surface):
        endpoint = os.getenv("SOCIAL_MCP_APPIUM_URL", "")
        parts = urlsplit(endpoint)
        if not (parts.hostname and (parts.scheme == "https" or
                parts.scheme == "http" and parts.hostname in {"localhost", "127.0.0.1", "::1"})):
            raise ValueError("Configure SOCIAL_MCP_APPIUM_URL for the device's Appium server (local HTTP or HTTPS).")
        from appium import webdriver
        from appium.options.android import UiAutomator2Options
        from appium.options.ios import XCUITestOptions

        app = operation_id.split(".")[0]
        if operation_id.startswith("facebook.messenger."):
            app = "messenger"
        elif operation_id == "instagram.professional.edits":
            app = "edits"
        is_ios = surface == "ios"
        app_id = APPS[app][int(is_ios)]
        options = XCUITestOptions() if is_ios else UiAutomator2Options()
        options.no_reset = True
        options.new_command_timeout = 600
        if is_ios:
            options.bundle_id = app_id
        if udid := os.getenv("SOCIAL_MCP_DEVICE_UDID"):
            options.udid = udid
        driver = webdriver.Remote(endpoint, options=options)
        try:
            driver.activate_app(app_id)
        except BaseException:
            driver.quit()
            raise
        return cls(driver, surface, app_id)

    @classmethod
    async def open(cls, operation_id, surface):
        return await asyncio.to_thread(cls._connect, operation_id, surface)

    def _check(self):
        if self.surface == "android":
            active = self.driver.current_package
        else:
            active = self.driver.execute_script("mobile: activeAppInfo").get("bundleId")
        if active != self.app_id:
            raise ValueError("Another app or system screen is active. Complete the picker, permission or sign-in step on your device and return to the social app.")

    def _inspect(self, screenshot, offset):
        self._check()
        root = ElementTree.fromstring(self.driver.page_source)
        controls = []
        for node in root.iter():
            attrs = node.attrib
            if attrs.get("visible") == "false" or attrs.get("displayed") == "false":
                continue
            if attrs.get("password") == "true" or "SecureTextField" in node.tag:
                continue
            row = {k: attrs[k][:500] for k in ("content-desc", "text", "resource-id", "name", "label",
                                                "value", "bounds", "x", "y", "width", "height")
                   if attrs.get(k)}
            if row:
                controls.append({"type": attrs.get("class") or node.tag, **row})
        image = self.driver.get_screenshot_as_png() if screenshot else None
        self._check()
        end = offset + 180
        return {"app_id": self.app_id, "controls": controls[offset:end], "next_offset": end if end < len(controls) else None,
                "viewport": self.driver.get_window_size()}, image

    async def inspect(self, screenshot, offset):
        return await asyncio.to_thread(self._inspect, screenshot, offset)

    def _act(self, action):
        self._check()
        driver = self.driver
        if isinstance(action, Click):
            if action.role:
                raise ValueError("Use an accessibility ID without a web role, or tap a point on the mobile screen.")
            elements = driver.find_elements("accessibility id", action.name)
            if len(elements) != 1:
                raise ValueError("Choose a unique accessibility ID or tap a point from the current screen.")
            elements[0].click()
        elif isinstance(action, Tap):
            driver.tap([action.point.pixels(driver.get_window_size())], action.hold_ms)
        elif isinstance(action, Drag):
            size = driver.get_window_size()
            driver.swipe(*action.start.pixels(size), *action.end.pixels(size), action.duration_ms)
        elif isinstance(action, Scroll):
            size = driver.get_window_size()
            x, high, low = size["width"] // 2, size["height"] // 4, size["height"] * 3 // 4
            start, end = (low, high) if action.direction == "down" else (high, low)
            driver.swipe(x, start, x, end, 400)
        elif isinstance(action, TypeText):
            driver.switch_to.active_element.send_keys(action.text)
        elif isinstance(action, Press):
            if self.surface == "android" and action.key in {"Enter", "Backspace", "Tab", "Space", "ArrowUp", "ArrowDown"}:
                codes = {"Enter": 66, "Backspace": 67, "Tab": 61, "Space": 62, "ArrowUp": 19, "ArrowDown": 20}
                driver.press_keycode(codes[action.key])
            else:
                raise ValueError("Tap the visible mobile keyboard or editing control for this key.")
        elif isinstance(action, Back):
            if self.surface == "ios":
                raise ValueError("Tap the visible back control in the iOS app.")
            driver.back()
        elif isinstance(action, Upload):
            raise ValueError("Choose media already on the device using the app's attachment control.")
        elif isinstance(action, SaveDownload):
            raise ValueError("Use the app's download or save control to save files on the device.")

    async def act(self, action):
        await asyncio.to_thread(self._act, action)

    async def close(self):
        await asyncio.to_thread(self.driver.quit)
