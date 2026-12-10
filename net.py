"""Bounded HTTPS JSON requests for provider adapters."""
import base64
import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class ProviderError(ValueError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, *, method="GET", query=None, form=None, json_body=None,
            headers=None, basic=None, return_headers=False, binary_body=None):
    if urlsplit(url).scheme != "https":
        raise ValueError("Provider API calls require HTTPS.")
    if query:
        url += ("&" if "?" in url else "?") + urlencode(query)
    headers = {"Accept": "application/json", **(headers or {})}
    data = binary_body
    if form is not None:
        data = urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    if json_body is not None:
        data = json.dumps(json_body).encode()
        headers["Content-Type"] = "application/json"
    if basic:
        credentials = ":".join(basic).encode()
        headers["Authorization"] = "Basic " + base64.b64encode(credentials).decode()
    req = Request(url, data=data, headers=headers, method=method)
    try:
        with build_opener(_NoRedirect()).open(req, timeout=25) as response:
            raw = response.read(4_000_001)
            if len(raw) > 4_000_000:
                raise ProviderError(None, "Provider response exceeded size limit.")
            result = json.loads(raw) if raw.strip() else {}
            if not isinstance(result, dict):
                raise ProviderError(None, "Provider returned an unexpected response.")
            return (result, response.headers) if return_headers else result
    except HTTPError as err:
        advice = {401: "Reconnect the account.", 403: "Check app permissions and account access.",
                  429: "Check the provider rate limit before trying again."}
        raise ProviderError(err.code, f"Provider returned HTTP {err.code}. " +
                            advice.get(err.code, "Check the request in your provider dashboard.")) from None
    except (URLError, OSError, UnicodeError, json.JSONDecodeError) as err:
        raise ProviderError(None, "Could not confirm the provider response.") from None
