"""Read posts, search Threads and moderate replies using scoped Graph API calls."""
import re
from typing import Any, Literal

from mcp.types import ToolAnnotations

from meta import THREADS_API, _bearer, _graph_version, _identifier
from net import request

POSTS = {
    "facebook": ("published_posts", "id,message,created_time,permalink_url"),
    "instagram": ("media", "id,caption,media_type,permalink,timestamp"),
    "threads": ("threads", "id,text,media_type,permalink,timestamp,username"),
}
READ = ToolAnnotations(readOnlyHint=True)


def object_id(value):
    if not re.fullmatch(r"[0-9]+(?:_[0-9]+)?", value):
        raise ValueError("Use a provider object ID returned by the platform.")
    return value


def page(url, headers, fields, limit, after, **filters):
    if not 1 <= limit <= 100:
        raise ValueError("Choose a limit from 1 to 100.")
    params = {"fields": fields, "limit": limit, **{k: v for k, v in filters.items() if v is not None}}
    if after:
        params["after"] = after
    result = request(url, query=params, headers=headers)
    if not isinstance(result.get("data"), list):
        raise ValueError("Meta returned no result list.")
    paging = result.get("paging", {})
    # Provider paging URLs can include credentials. Return only the opaque next cursor.
    return {"items": [{k: row[k] for k in fields.split(",") if k in row} for row in result["data"]],
            "next_cursor": paging.get("cursors", {}).get("after") if paging.get("next") else None}


def register(mcp, credential):
    def connection(target, platforms):
        platform = target.partition(":")[0]
        if platform not in platforms:
            raise ValueError("Choose a connected target for " + ", ".join(sorted(platforms)) + ".")
        config, account = credential(platform, target)
        graph = f"{THREADS_API}/v1.0" if platform == "threads" else f"https://graph.facebook.com/{_graph_version(config)}"
        return platform, graph, object_id(account["id"]), _bearer(account["access_token"])

    @mcp.tool(annotations=READ)
    def list_meta_posts(target: str, limit: int = 25, after: str | None = None) -> dict[str, Any]:
        """List published posts and provider IDs on a connected Facebook Page, Instagram or Threads profile."""
        platform, graph, owner, headers = connection(target, POSTS)
        edge, fields = POSTS[platform]
        return page(f"{graph}/{owner}/{edge}", headers, fields, limit, after)

    @mcp.tool(annotations=READ)
    def search_threads_posts(target: str, query: str, sort: Literal["TOP", "RECENT"] = "TOP",
                            mode: Literal["KEYWORD", "TAG"] = "KEYWORD", author_username: str | None = None,
                            media_type: Literal["TEXT", "IMAGE", "VIDEO"] | None = None, since: str | None = None,
                            until: str | None = None, limit: int = 25, after: str | None = None) -> dict[str, Any]:
        """Search Threads by keyword or topic, author, media type and date. Connect with access=['search'].
        Use ISO dates or Unix seconds. Public results require provider approval for threads_keyword_search.
        """
        if not query.strip():
            raise ValueError("Supply a search term.")
        _, graph, _, headers = connection(target, {"threads"})
        return page(graph + "/keyword_search", headers, POSTS["threads"][1], limit, after,
                    q=query, search_type=sort, search_mode=mode, author_username=author_username,
                    media_type=media_type, since=since, until=until)

    @mcp.tool(annotations=READ)
    def get_threads_insights(target: str, post_id: str | None = None) -> dict[str, Any]:
        """Read engagement metrics for your Threads profile or one of its posts. Connect with access=['insights']."""
        _, graph, owner, headers = connection(target, {"threads"})
        if post_id:
            url = f"{graph}/{object_id(post_id)}/insights"
            metrics = "views,likes,replies,reposts,quotes,shares"
        else:
            url = f"{graph}/{owner}/threads_insights"
            metrics = "views,likes,replies,reposts,quotes,followers_count"
        reply = request(url, query={"metric": metrics}, headers=headers)
        return {"metrics": reply["data"]}

    @mcp.tool(annotations=READ)
    def list_meta_comments(target: str, post_id: str, limit: int = 25, after: str | None = None) -> dict[str, Any]:
        """Read comments on Instagram media or replies to a Threads post. Connect with access=['comments']."""
        platform, graph, _, headers = connection(target, {"instagram", "threads"})
        edge = "comments" if platform == "instagram" else "replies"
        return page(f"{graph}/{object_id(post_id)}/{edge}", headers, "id,text,timestamp", limit, after)

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, idempotentHint=False))
    def reply_to_instagram_comment(target: str, comment_id: str, message: str) -> dict[str, Any]:
        """Send a public reply to a specific comment on your Instagram media. Connect with access=['comments'].
        If the provider response is uncertain, inspect the conversation before sending again.
        """
        if not message.strip():
            raise ValueError("Supply the reply text.")
        _, graph, _, headers = connection(target, {"instagram"})
        result = request(f"{graph}/{object_id(comment_id)}/replies", method="POST", headers=headers, form={"message": message})
        return {"reply_id": _identifier(result)}

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=True))
    def set_meta_comment_visibility(target: str, comment_id: str, hidden: bool) -> dict[str, Any]:
        """Hide or unhide an Instagram comment or a top-level Threads reply. Connect with access=['comments']."""
        platform, graph, _, headers = connection(target, {"instagram", "threads"})
        edge = "/manage_reply" if platform == "threads" else ""
        result = request(f"{graph}/{object_id(comment_id)}{edge}", method="POST", headers=headers,
                         form={"hide": "true" if hidden else "false"})
        if result.get("success") is not True:
            raise ValueError("Meta did not confirm the change. Check the comment before retrying.")
        return {"comment_id": comment_id, "hidden": hidden}
