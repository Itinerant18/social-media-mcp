---
name: social-post
description: Draft and review a social media post, then publish on request. Supports LinkedIn posts, Instagram Reels, Stories and carousels, Facebook Pages, Threads and X.
---

The user's content: $ARGUMENTS

1. Identify the requested account, destination and format. Call `list_accounts` for OAuth publishing targets. For a group post, Story poll, personal Facebook status or another app-only format, use the `/social` operation workflow to open the composer on the signed-in account. When a required OAuth target is missing, offer the connection flow or an available signed-in route.
2. If the content is missing, ask for it.
3. For OAuth targets, use `create_draft` for text or supported single images, `create_linkedin_draft` for LinkedIn options, or `create_meta_media_draft` for Instagram and Threads videos, carousels, Instagram Reels and Stories. For interactive operations, prepare the content in the selected composer.
4. Show each destination, media and exact text. Ask for confirmation before publishing.
5. For an OAuth draft, call `publish_post` and then `get_post`. For a signed-in workflow, use the visible publish control and inspect the result. Report the receipt or the outcome visible on screen for each destination.

Never publish without explicit user confirmation.
