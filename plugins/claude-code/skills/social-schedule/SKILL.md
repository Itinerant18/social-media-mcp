---
name: social-schedule
description: Schedule social media posts for connected LinkedIn, Instagram, Facebook Page, Threads or X accounts. Confirm the destination, date and time zone.
---

Input: $ARGUMENTS

1. Extract the post text and a future ISO 8601 date-time with a UTC offset (for example `2027-01-15T09:00:00+05:30`). If the time is vague (for example "tomorrow morning"), ask for the exact time.
2. Call `list_accounts` for OAuth destinations. For app-only formats or native scheduling, use the `/social` workflow to find scheduling controls for the requested account. Check the time zone shown by the provider.
3. Prepare the draft using `create_draft`, `create_meta_media_draft`, `create_linkedin_draft` or the platform composer. Show the destination, draft and time and ask for confirmation.
4. On confirmation, queue an OAuth draft with `schedule_post` and check it with `get_post`. For native scheduling, submit the schedule in the app and verify it on the platform's scheduled posts screen.

A running worker delivers SocialKit's queued drafts. For these drafts, mention that the MCP or `socialkit-mcp --worker` must be running at delivery time.
