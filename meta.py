"""Direct OAuth and publishing adapters for Facebook Pages, Instagram and Threads."""

import re
import time
from typing import Literal
from urllib.parse import urlencode, urlsplit

from pydantic import BaseModel, ConfigDict

from net import request


THREADS_API = "https://graph.threads.com"
SCOPES = {
    "facebook": "pages_show_list,pages_read_engagement,pages_manage_posts",
    "instagram": "pages_show_list,pages_read_engagement,instagram_basic,instagram_content_publish",
    "threads": "threads_basic,threads_content_publish",
}
OPTIONAL_SCOPES = {
    "instagram": {"comments": "instagram_manage_comments"},
    "threads": {"comments": "threads_read_replies,threads_manage_replies", "search": "threads_keyword_search",
                "insights": "threads_manage_insights"},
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
        params["scope"] = ",".join([SCOPES[platform], *config.get("extra_scopes", [])])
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


def _wait_for_containers(graph, container_ids, field, headers):
    pending = list(container_ids)
    for attempt in range(5):
        if attempt:
            time.sleep(60)
        for identifier in pending.copy():
            reply = request(f"{graph}/{identifier}", query={"fields": field}, headers=headers)
            status = reply.get(field)
            if status == "FINISHED":
                pending.remove(identifier)
            elif status != "IN_PROGRESS":
                raise ValueError(f"Meta media container {identifier} has status {status or 'unknown'}.")
        if not pending:
            return
    raise ValueError("Meta media is still processing. No publish call was made.")


class MediaItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["image", "video"]
    url: str
    alt_text: str | None = None


class MediaPreparationError(ValueError):
    """No public publish request was sent."""


def prepare_media(platform, format, media, text):
    if platform not in {"instagram", "threads"}:
        raise ValueError("Select an Instagram or Threads target from list_accounts.")
    if format == "carousel":
        if not 2 <= len(media) <= 20:
            raise ValueError("Supply 2 to 20 ordered images or videos for a carousel.")
    elif len(media) != 1:
        raise ValueError("Supply one media item for this format.")
    if platform == "threads" and format in {"reel", "story"}:
        raise ValueError("Threads supports feed or carousel media.")
    if format == "reel" and media[0].kind != "video":
        raise ValueError("A Reel requires a video.")
    if format == "story" and text:
        raise ValueError("Supply the finished Story media without a caption.")
    if len(text) > (500 if platform == "threads" else 2200):
        raise ValueError("The caption exceeds the platform limit.")
    for item in media:
        url = urlsplit(item.url)
        if url.scheme != "https" or not url.hostname or url.username is not None or url.password is not None:
            raise ValueError("Supply a publicly accessible HTTPS media URL.")
        if item.alt_text and platform == "instagram" and (item.kind != "image" or format == "story"):
            raise ValueError("Instagram alt text requires a feed or carousel image.")
    return {"format": format, "media": [item.model_dump(exclude_none=True) for item in media]}


def publish_media(platform, config, account, text, options):
    threads = platform == "threads"
    graph = f"{THREADS_API}/v1.0" if threads else f"https://graph.facebook.com/{_graph_version(config)}"
    edge, publish_edge, status = ("threads", "threads_publish", "status") if threads else ("media", "media_publish", "status_code")
    endpoint = f"{graph}/{account['id']}"
    headers = _bearer(account["access_token"])
    format = options["format"]
    caption = {"text" if threads else "caption": text} if text else {}
    try:
        children = []
        for item in options["media"]:
            kind = item["kind"]
            params = {} if kind == "text" else {kind + "_url": item["url"]}
            if threads:
                params["media_type"] = kind.upper()
            elif format == "story":
                params["media_type"] = "STORIES"
            elif kind == "video":
                params["media_type"] = "VIDEO" if format == "carousel" else "REELS"
            if item.get("alt_text"):
                params["alt_text"] = item["alt_text"]
            params.update({"is_carousel_item": "true"} if format == "carousel" else caption)
            children.append(_identifier(request(f"{endpoint}/{edge}", method="POST", form=params, headers=headers)))
        _wait_for_containers(graph, children, status, headers)
        creation_id = children[0]
        if format == "carousel":
            params = {"media_type": "CAROUSEL", "children": ",".join(children), **caption}
            creation_id = _identifier(request(f"{endpoint}/{edge}", method="POST", form=params, headers=headers))
            _wait_for_containers(graph, [creation_id], status, headers)
    except ValueError as err:
        raise MediaPreparationError(str(err)) from None
    return _identifier(request(f"{endpoint}/{publish_edge}", method="POST",
                               form={"creation_id": creation_id}, headers=headers))


def publish(platform, config, account, text, image_url):
    if platform == "facebook":
        graph = f"https://graph.facebook.com/{_graph_version(config)}"
        identifier = account["id"]
        headers = _bearer(account["access_token"])
        if image_url:
            reply = request(f"{graph}/{identifier}/photos", method="POST",
                            form={"caption": text, "url": image_url}, headers=headers)
            return str(reply.get("post_id") or _identifier(reply))
        reply = request(f"{graph}/{identifier}/feed", method="POST", form={"message": text}, headers=headers)
        return _identifier(reply)

    if platform not in {"threads", "instagram"}:
        raise ValueError("Unsupported Meta platform.")
    if platform == "instagram" and not image_url:
        raise ValueError("Instagram feed posts require a public JPEG image URL.")
    item = {"kind": "image", "url": image_url} if image_url else {"kind": "text"}
    return publish_media(platform, config, account, text, {"format": "feed", "media": [item]})
