"""Member shares for LinkedIn's self-serve Share on LinkedIn product."""
import os
import re
from pathlib import Path
from urllib.parse import quote, urlsplit

from net import request

API = "https://api.linkedin.com/v2"
MAX_IMAGE = 5 * 1024 * 1024


def prepare(text, audience, article_url, title, description, image_file, reshare_urn):
    if len(text) > 3000:
        raise ValueError("LinkedIn commentary exceeds 3,000 characters.")
    if audience not in {"PUBLIC", "CONNECTIONS"}:
        raise ValueError("Unknown LinkedIn audience.")
    if sum(bool(value) for value in (article_url, image_file, reshare_urn)) > 1:
        raise ValueError("Choose one attachment or reshare per LinkedIn draft.")
    if not text.strip() and not any((article_url, image_file, reshare_urn)):
        raise ValueError("Supply text, a link, an image, or a post to reshare.")
    if (title or description) and not (article_url or image_file):
        raise ValueError("Titles and descriptions belong to image or article attachments.")
    options = {"audience": audience}
    if article_url:
        parsed = urlsplit(article_url)
        if parsed.scheme not in {"https", "http"} or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Supply an absolute public article URL.")
        options["article_url"] = article_url
    if reshare_urn:
        if not re.fullmatch(r"urn:li:(?:share|ugcPost):[0-9]+", reshare_urn):
            raise ValueError("Supply the original share or ugcPost URN.")
        options["reshare_urn"] = reshare_urn
    if title:
        options["title"] = title
    if description:
        options["description"] = description
    data = None
    if image_file:
        root = Path(os.getenv("SOCIAL_MCP_MEDIA_DIR") or Path(__file__).with_name("media")).resolve()
        path = (root / image_file).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError("Choose a file inside SOCIAL_MCP_MEDIA_DIR (default: media beside server.py).")
        with path.open("rb") as source:
            data = source.read(MAX_IMAGE + 1)
        if len(data) > MAX_IMAGE or not data.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")):
            raise ValueError("Choose a JPEG or PNG up to 5 MiB.")
        options["image_file"] = path.name
    return options, data


def _upload_image(owner, headers, data):
    registration = {"owner": owner, "recipes": ["urn:li:digitalmediaRecipe:feedshare-image"],
                    "serviceRelationships": [{"identifier": "urn:li:userGeneratedContent", "relationshipType": "OWNER"}],
                    "supportedUploadMechanism": ["SYNCHRONOUS_UPLOAD"]}
    reply = request(API + "/assets?action=registerUpload", method="POST", headers=headers,
                    json_body={"registerUploadRequest": registration}).get("value", {})
    mechanism = reply.get("uploadMechanism", {}).get("com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest", {})
    upload_url = mechanism.get("uploadUrl", "")
    parsed = urlsplit(upload_url)
    if (parsed.scheme != "https" or parsed.hostname != "api.linkedin.com" or parsed.port not in (None, 443)
            or parsed.username or parsed.password or not reply.get("asset")):
        raise ValueError("Unexpected LinkedIn upload destination or missing asset ID.")
    request(upload_url, method="PUT", headers={**headers, "Content-Type": "application/octet-stream"}, binary_body=data)
    return reply["asset"]


def publish(account, text, options, image_bytes=None):
    owner = "urn:li:person:" + account["id"]
    headers = {"Authorization": "Bearer " + account["access_token"], "X-Restli-Protocol-Version": "2.0.0"}
    share = {"shareCommentary": {"text": text}, "shareMediaCategory": "NONE"}
    if options.get("article_url") or image_bytes:
        media = {"status": "READY"}
        if image_bytes:
            share["shareMediaCategory"] = "IMAGE"
            media["media"] = _upload_image(owner, headers, image_bytes)
        else:
            share["shareMediaCategory"] = "ARTICLE"
            media["originalUrl"] = options["article_url"]
        for field in ("title", "description"):
            if field in options:
                media[field] = {"text": options[field]}
        share["media"] = [media]
    body = {"author": owner, "lifecycleState": "PUBLISHED",
            "specificContent": {"com.linkedin.ugc.ShareContent": share},
            "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": options["audience"]}}
    if options.get("reshare_urn"):
        body["responseContext"] = {"parent": options["reshare_urn"]}
    reply, response_headers = request(API + "/ugcPosts", method="POST", headers=headers, json_body=body, return_headers=True)
    post_id = reply.get("id") or next((v for k, v in response_headers.items() if k.lower() == "x-restli-id"), None)
    if not post_id:
        raise ValueError("LinkedIn returned no post ID. Check the account before retrying.")
    return str(post_id)


def modify(account, urn, commentary):
    if not re.fullmatch(r"urn:li:(?:share|ugcPost):[0-9]+", urn):
        raise ValueError("The saved LinkedIn receipt is not a post URN.")
    url = "https://api.linkedin.com/rest/posts/" + quote(urn, safe="")
    headers = {"Authorization": "Bearer " + account["access_token"], "X-Restli-Protocol-Version": "2.0.0",
               "Linkedin-Version": os.getenv("LINKEDIN_API_VERSION") or "202611"}
    if commentary is None:
        request(url, method="DELETE", headers=headers)
    else:
        headers["X-RestLi-Method"] = "PARTIAL_UPDATE"
        # The Posts API treats these characters as markup in its little-text format.
        escaped = re.sub(r"([\\|{}@\[\]()<>#*_~])", r"\\\1", commentary)
        request(url, method="POST", headers=headers, json_body={"patch": {"$set": {"commentary": escaped}}})
