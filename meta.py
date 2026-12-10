"""Direct OAuth and publishing adapters for Facebook Pages, Instagram and Threads."""

import re
import time
from urllib.parse import urlencode, urlsplit

from net import request


THREADS_API = "https://graph.threads.com"
SCOPES = {
    "facebook": "pages_show_list,pages_read_engagement,pages_manage_posts",
    "instagram": "pages_show_list,pages_read_engagement,instagram_basic,instagram_content_publish",
    "threads": "threads_basic,threads_content_publish",
}


def _graph_version(config):
    version = config.get("graph_version") or "v27.0"
    if not re.fullmatch(r"v[0-9]+\.[0-9]+", version):
        raise ValueError("Set the Facebook Graph API version in the form v27.0.")
    return version


def authorize(platform, config, state, challenge):
    params = {
        "client_id": config["client_id"],
        "redirect_uri": config["redirect_uri"],
        "state": state,
        "response_type": "code",
    }
    if platform == "threads":
        redirect = urlsplit(config["redirect_uri"])
        if redirect.scheme != "https" or redirect.hostname in (None, "localhost", "127.0.0.1", "::1"):
            raise ValueError("Threads requires a registered HTTPS callback on a named host.")
        endpoint = "https://threads.com/oauth/authorize"
    else:
        endpoint = f"https://www.facebook.com/{_graph_version(config)}/dialog/oauth"
    if platform != "threads" and config.get("config_id"):
        params["config_id"] = config["config_id"]
    else:
        params["scope"] = SCOPES[platform]
    return endpoint + "?" + urlencode(params)


def _token(reply):
    token = reply.get("access_token")
    if not isinstance(token, str) or not token:
        raise ValueError("Meta returned no access token. Reconnect the account.")
    return token


def _threads_credentials(reply):
    try:
        lifetime = int(reply["expires_in"])
        if lifetime <= 0:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise ValueError("Threads returned an unusable token lifetime. Reconnect the account.") from None
    return {"access_token": _token(reply), "expires_at": int(time.time()) + lifetime}


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


def _discover_pages(platform, graph, user_token):
    fields = "id,name,access_token,tasks"
    if platform == "instagram":
        fields += ",instagram_business_account{id,username}"
    query = {"fields": fields, "limit": 100}
    accounts = {}
    seen_cursors = set()
    while True:
        batch = request(f"{graph}/me/accounts", query=query.copy(), headers=_bearer(user_token))
        for page in batch.get("data", []):
            tasks = set(page.get("tasks", []))
            if tasks and tasks.isdisjoint({"CREATE_CONTENT", "MANAGE", "PROFILE_PLUS_CREATE_CONTENT",
                                           "PROFILE_PLUS_FULL_CONTROL", "PROFILE_PLUS_MANAGE"}):
                continue
            target = page if platform == "facebook" else page.get("instagram_business_account")
            if target and target.get("id") and page.get("access_token"):
                identifier = str(target["id"])
                accounts[identifier] = {
                    "id": identifier,
                    "name": target.get("username") or page.get("name") or identifier,
                    "access_token": _token(page),
                    "expires_at": None,
                }
        paging = batch.get("paging", {})
        if not paging.get("next"):
            break
        cursor = paging.get("cursors", {}).get("after")
        if not cursor or cursor in seen_cursors:
            raise ValueError("Meta returned an invalid Page list cursor. Reconnect to try again.")
        seen_cursors.add(cursor)
        query["after"] = cursor
    if not accounts:
        if platform == "instagram":
            raise ValueError("Select a Facebook Page linked to an Instagram professional account with publishing access.")
        raise ValueError("Select a Facebook Page where you have permission to create content.")
    return list(accounts.values())


def exchange(platform, config, code, verifier):
    params = {key: config[key] for key in ("client_id", "client_secret", "redirect_uri")}
    params["code"] = code
    if platform == "threads":
        params["grant_type"] = "authorization_code"
        short = request(f"{THREADS_API}/oauth/access_token", method="POST", form=params)
        long_token = request(f"{THREADS_API}/access_token", query={
            "client_secret": config["client_secret"],
            "grant_type": "th_exchange_token",
            "access_token": _token(short),
        })
        credentials = _threads_credentials(long_token)
        profile = request(f"{THREADS_API}/v1.0/me", query={"fields": "id,username"},
                          headers=_bearer(credentials["access_token"]))
        identifier = _identifier(profile)
        return [{"id": identifier, "name": profile.get("username") or identifier, **credentials}]

    graph = f"https://graph.facebook.com/{_graph_version(config)}"
    endpoint = f"{graph}/oauth/access_token"
    short = request(endpoint, query=params)
    long_token = request(endpoint, query={
        "grant_type": "fb_exchange_token",
        "client_id": config["client_id"],
        "client_secret": config["client_secret"],
        "fb_exchange_token": _token(short),
    })
    return _discover_pages(platform, graph, _token(long_token))


def refresh(platform, config, account):
    if platform != "threads":
        raise ValueError("Reconnect through Facebook Login to obtain a new Page token.")
    if account["expires_at"] <= time.time():
        raise ValueError("The Threads token has expired. Reconnect the Threads account.")
    reply = request(f"{THREADS_API}/refresh_access_token", query={
        "grant_type": "th_refresh_token",
        "access_token": account["access_token"],
    })
    return {**account, **_threads_credentials(reply)}


def _identifier(reply):
    if not reply.get("id"):
        raise ValueError("Meta returned no identifier for the requested object.")
    return str(reply["id"])


def _wait_for_container(graph, container_id, field, headers):
    for attempt in range(5):
        if attempt:
            time.sleep(60)
        reply = request(f"{graph}/{container_id}", query={"fields": field}, headers=headers)
        status = reply.get(field)
        if status == "FINISHED":
            return
        if status != "IN_PROGRESS":
            raise ValueError(f"Meta media container {container_id} has status {status or 'unknown'}.")
    raise ValueError(f"Meta media container {container_id} is still processing. No publish call was made.")


def publish(platform, config, account, text, image_url):
    identifier = account["id"]
    headers = _bearer(account["access_token"])
    graph = (f"{THREADS_API}/v1.0" if platform == "threads"
             else f"https://graph.facebook.com/{_graph_version(config)}")
    if platform == "facebook":
        if image_url:
            reply = request(f"{graph}/{identifier}/photos", method="POST",
                            form={"caption": text, "url": image_url}, headers=headers)
            return str(reply.get("post_id") or _identifier(reply))
        reply = request(f"{graph}/{identifier}/feed", method="POST", form={"message": text}, headers=headers)
        return _identifier(reply)

    if platform == "instagram":
        if not image_url:
            raise ValueError("Instagram feed posts require a public JPEG image URL.")
        params = {"image_url": image_url, "caption": text}
        create_edge, publish_edge, status_field = "media", "media_publish", "status_code"
    elif platform == "threads":
        params = {"media_type": "IMAGE" if image_url else "TEXT", "text": text}
        if image_url:
            params["image_url"] = image_url
        create_edge, publish_edge, status_field = "threads", "threads_publish", "status"
    else:
        raise ValueError("Unsupported Meta platform.")
    container = request(f"{graph}/{identifier}/{create_edge}", method="POST", form=params, headers=headers)
    container_id = _identifier(container)
    _wait_for_container(graph, container_id, status_field, headers)
    reply = request(f"{graph}/{identifier}/{publish_edge}", method="POST",
                    form={"creation_id": container_id}, headers=headers)
    return _identifier(reply)
