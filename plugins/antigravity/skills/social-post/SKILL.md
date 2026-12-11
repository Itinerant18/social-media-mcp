---
name: social-post
description: Draft a social media post for review, then publish it to the connected targets. Use when the user asks to post, publish or share content on social media.
---

The user's content: $ARGUMENTS

1. Call `list_accounts`. If there are no targets, offer `/social-connect` and stop.
2. If the content is missing, ask for it.
3. Call `create_draft` with the connected targets and the text. Use `create_linkedin_draft` instead when LinkedIn-specific options are needed (image, article URL, reshare, audience).
4. Show each destination and the exact text. Ask for confirmation before publishing.
5. Only after explicit confirmation, call `publish_post` with the draft ID, then `get_post` and report every destination's state and provider post ID.

Never publish without explicit user confirmation.
