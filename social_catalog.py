"""Discoverable operations and their provider-specific entry points."""
import re
import tomllib
from pathlib import Path
from typing import Literal

SocialPlatform = Literal["linkedin", "threads", "instagram", "facebook"]
Surface = Literal["web", "android", "ios"]

RETIRED = {
    "linkedin.content.audio_event": ("LinkedIn retired native audio events. Use LinkedIn Live with a streaming partner.",
                                    "https://www.linkedin.com/help/linkedin/answer/a7144422"),
    "instagram.content.live_shopping": ("Instagram retired product tagging in Live Shopping broadcasts.",
        "https://business.facebook.com/business/news/instagram/instagram-live-shopping-reach-customers"),
    "instagram.discovery.guides": ("Instagram retired Guides and converted existing Guides into Collections.",
        "https://www.socialmediatoday.com/news/instagrams-retiring-guides-posting-option-next-month/699984/"),
    "instagram.messaging.post_notes": ("Instagram removed Notes on feed posts and Reels.",
                                      "https://www.instagram.com/reel/DHqWmG4SDgr/"),
}

MOBILE_FIRST = {
    "linkedin.messaging.attachments", "threads.posting.music", "instagram.content.story",
    "instagram.content.close_friends", "instagram.content.live", "instagram.professional.edits",
    "instagram.professional.avatar", "instagram.stories.stickers", "instagram.stories.draw",
    "instagram.reels.audio", "instagram.reels.create", "instagram.messaging.notes",
    "instagram.messaging.ephemeral", "instagram.discovery.qr", "facebook.community.dating",
}

# These shortcuts implement specific variants of the broader interactive operations.
SHORTCUTS = {
    "linkedin.profile.view": "linkedin_member_profile for your connected member",
    "linkedin.content.post": "create_linkedin_draft for text, one image or an article link",
    "linkedin.content.repost": "create_linkedin_draft with reshare_urn",
    "linkedin.content.edit_post": "linkedin_edit_post for a local delivery",
    "linkedin.content.delete_post": "linkedin_delete_post for a local delivery",
    "linkedin.content.schedule": "schedule_post for an existing member draft",
    "threads.posting.post": "create_draft for text or an image, create_meta_media_draft for videos and carousels",
    "threads.posting.draft": "create_draft for a local draft",
    "instagram.content.feed": "create_meta_media_draft for professional accounts",
    "instagram.content.reel": "create_meta_media_draft with format=reel",
    "instagram.content.story": "create_meta_media_draft with format=story for eligible business accounts",
    "instagram.content.schedule": "schedule_post for an existing professional account draft",
    "facebook.pages.publish": "create_draft then publish_post or schedule_post for Page text or photos",
    "facebook.pages.posts": "list_meta_posts for a connected Page",
    "instagram.content.published": "list_meta_posts for a connected Instagram professional account",
    "threads.posting.published": "list_meta_posts for a connected Threads profile",
    "threads.discovery.search": "search_threads_posts for keyword, topic, date, author and media filters",
    "threads.profile.insights": "get_threads_insights for connected profile or post engagement metrics",
    "threads.engagement.moderate": "list_meta_comments and set_meta_comment_visibility for top-level replies",
    "instagram.engagement.comments": "list_meta_comments, reply_to_instagram_comment or set_meta_comment_visibility",
}

# The optional LinkedIn server has its own browser login and tool namespace.
WORKSPACE_TOOLS = {
    "linkedin.profile.view": ["browser_get_my_profile", "browser_get_person_profile"],
    "linkedin.network.invite": ["browser_connect_with_person"],
    "linkedin.messaging.chat": ["browser_get_inbox", "browser_get_conversation", "browser_send_message",
                                "browser_reply_to_conversation"],
    "linkedin.messaging.archive": ["browser_archive_conversation"],
    "linkedin.messaging.search": ["browser_search_conversations"],
    "linkedin.search.find": ["browser_search_people", "browser_search_companies", "browser_search_posts", "browser_search_jobs"],
    "linkedin.jobs.search": ["browser_search_jobs", "browser_get_job_details"],
    "linkedin.jobs.save": ["browser_get_saved_jobs", "browser_save_job"],
    "linkedin.jobs.apply": ["browser_get_job_apply_url", "browser_get_easy_apply_form", "browser_submit_easy_apply"],
}

# Some actions live in a different product area from the rest of their section.
START_URLS = {
    "linkedin.communities.learning": "https://www.linkedin.com/learning/",
    "linkedin.business.campaigns": "https://www.linkedin.com/campaignmanager/",
    "linkedin.business.premium": "https://www.linkedin.com/premium/",
    "threads.discovery.search": "https://www.threads.com/search",
    "threads.profile.ads": "https://adsmanager.facebook.com/",
    "instagram.professional.ads": "https://adsmanager.facebook.com/",
    "facebook.business.ads": "https://adsmanager.facebook.com/",
    "facebook.community.saved": "https://www.facebook.com/saved/",
    "facebook.friends.birthdays": "https://www.facebook.com/events/birthdays/",
    "facebook.settings.ai": "https://www.facebook.com/",
}


def _load():
    with Path(__file__).with_name("social_capabilities.toml").open("rb") as file:
        platforms = tomllib.load(file)
    operations = {}
    for platform, sections in platforms.items():
        for section, entries in sections.items():
            for name, description in entries.items():
                if name == "url":
                    continue
                key = f"{platform}.{section}.{name}"
                entry = {"id": key, "description": description}
                if key in RETIRED:
                    reason, source = RETIRED[key]
                    entry.update(availability="retired", reason=reason, source=source, surfaces=[])
                else:
                    surfaces = ["android", "ios", "web"] if key in MOBILE_FIRST else ["web", "android", "ios"]
                    if key in {"instagram.professional.edits", "facebook.community.dating"}:
                        surfaces = ["android", "ios"]
                    entry.update(availability="check_signed_in_ui", surfaces=surfaces)
                    if "web" in surfaces:
                        entry["start_url"] = START_URLS.get(key, entries["url"])
                    if key in SHORTCUTS:
                        entry["dedicated_tool"] = SHORTCUTS[key]
                    if key in WORKSPACE_TOOLS:
                        entry["optional_workspace_tools"] = WORKSPACE_TOOLS[key]
                operations[key] = entry
    return operations


OPERATIONS = _load()


def search(platform, query, offset, limit):
    if offset < 0 or not 1 <= limit <= 100:
        raise ValueError("Choose a nonnegative offset and a limit from 1 to 100.")
    terms = re.findall(r"\w+", query.casefold().replace("_", " "))
    matches = []
    for key, row in OPERATIONS.items():
        if platform and key.split(".")[0] != platform:
            continue
        haystack = (key.replace("_", " ") + " " + row["description"]).casefold()
        if all(term in haystack for term in terms):
            matches.append(row)
    end = offset + limit
    return {"total": len(matches), "operations": matches[offset:end],
            "next_offset": end if end < len(matches) else None}
