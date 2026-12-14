"""Single-user browser consent for a local stdio client."""
import base64
import hashlib
import os
import re
import secrets
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import meta
import x_linkedin

ADAPTERS = {"facebook": meta, "instagram": meta, "threads": meta,
            "x": x_linkedin, "linkedin": x_linkedin}


def config_for(platform, *, require=True):
    prefix = platform.upper()
    port = int(os.getenv("SOCIAL_MCP_PORT", "8765"))
    base = os.getenv("SOCIAL_MCP_CALLBACK_BASE", f"http://127.0.0.1:{port}").rstrip("/")
    origin = urlsplit(base)
    if (not origin.hostname or origin.username or origin.password or origin.path or origin.query or origin.fragment
            or not (origin.scheme == "https" or
                    origin.scheme == "http" and origin.hostname in {"127.0.0.1", "localhost"})):
        raise ValueError("Set SOCIAL_MCP_CALLBACK_BASE to an HTTPS origin or local loopback HTTP origin.")
    config = {
        "client_id": os.getenv(prefix + "_CLIENT_ID"),
        "client_secret": os.getenv(prefix + "_CLIENT_SECRET"),
        "config_id": os.getenv(prefix + "_CONFIG_ID"),
        "redirect_uri": base + "/oauth/callback/" + platform,
        "graph_version": os.getenv("META_GRAPH_VERSION", "v27.0"),
    }
    if not re.fullmatch(r"v[0-9]+\.[0-9]+", config["graph_version"]):
        raise ValueError("Set META_GRAPH_VERSION to a version such as v27.0.")
    if require and not (config["client_id"] and config["client_secret"]):
        raise ValueError(f"Set {prefix}_CLIENT_ID and {prefix}_CLIENT_SECRET in .env and restart the MCP server.")
    return config


class Consent:
    def __init__(self, store):
        self.store = store
        self.pending = {}
        self.lock = threading.Lock()
        self.listener = None
        self.start_path = None
        self.local_platform = None
        self.connected = threading.Event()

    def connect_in_browser(self, platform):
        """Keep the callback on the same host as the user's desktop browser."""
        config_for(platform)
        self.local_platform = platform
        self.start_path = "/connect/" + secrets.token_urlsafe(32)
        self._listen()
        try:
            start_url = f"http://127.0.0.1:{self.listener.server_port}{self.start_path}"
            print(f"Open in a browser on this computer: {start_url}", flush=True)
            webbrowser.open(start_url)
            if not self.connected.wait(3600):
                raise SystemExit("Connection window expired. Run --connect again.")
        finally:
            self.close()

    def begin(self, platform, access=None):
        config = config_for(platform)
        optional = meta.OPTIONAL_SCOPES.get(platform, {})
        if set(access or []) - optional.keys():
            raise ValueError("The requested optional access is unavailable for this provider.")
        config["extra_scopes"] = [optional[name] for name in dict.fromkeys(access or [])]
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
        digest = hashlib.sha256(verifier.encode()).digest()
        challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
        url = ADAPTERS[platform].authorize(platform, config, state, challenge)
        with self.lock:
            if not self.listener:
                self._listen()
            now = time.monotonic()
            self.pending = {k: v for k, v in self.pending.items() if v[0] > now}
            self.pending[state] = (now + 600, platform, verifier, config)
        return {"authorization_url": url, "expires_in_seconds": 600}

    def complete(self, path, params):
        state = params.get("state", [])
        if len(state) != 1:
            return 400, "Missing or ambiguous authorization state."
        with self.lock:
            item = self.pending.get(state[0])
            if not item or item[0] < time.monotonic() or path != "/oauth/callback/" + item[1]:
                return 400, "Invalid or expired connection link. Start a new connection from your agent."
            del self.pending[state[0]]
        _, platform, verifier, config = item
        if params.get("error") or len(params.get("code", [])) != 1:
            return 400, "Consent was canceled or incomplete. Start a new connection to try again."
        try:
            accounts = ADAPTERS[platform].exchange(platform, config, params["code"][0], verifier)
            if not accounts:
                return 400, "No eligible account was found. Check access in the provider dashboard."
            self.store.save_accounts(platform, accounts)
        except ValueError as err:
            # Adapters and HTTP client expose only local, sanitized diagnostic messages.
            return 400, str(err)
        except Exception:
            return 500, "Connection could not be saved. Check local storage and app configuration."
        return 200, f"Connected {len(accounts)} {platform} account(s). Return to your agent and list accounts."

    def _listen(self):
        consent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass  # The query string contains an authorization code.

            def do_GET(self):
                parsed = urlsplit(self.path)
                if consent.start_path and self.path == consent.start_path:
                    # Only the local browser can initiate another consent attempt.
                    if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
                        self.send_error(400)
                        return
                    flow = consent.begin(consent.local_platform)
                    self.send_response(302)
                    self.send_header("Location", flow["authorization_url"])
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Referrer-Policy", "no-referrer")
                    self.end_headers()
                    return
                if parsed.path not in {"/oauth/callback/" + p for p in ADAPTERS}:
                    status, message = 404, "Unknown callback."
                else:
                    status, message = consent.complete(parsed.path, parse_qs(parsed.query))
                data = message.encode()
                self.send_response(status)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                if status == 200:
                    consent.connected.set()

        port = int(os.getenv("SOCIAL_MCP_PORT", "8765"))
        try:
            self.listener = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        except OSError:
            raise ValueError(f"Cannot bind callback port {port}. Close the other consent listener or configure a different port.") from None
        threading.Thread(target=self.listener.serve_forever, daemon=True).start()

    def close(self):
        if self.listener:
            self.listener.shutdown()
            self.listener.server_close()
