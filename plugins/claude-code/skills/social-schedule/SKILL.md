---
name: social-schedule
description: Schedule a social media post for a future time. Use when the user wants a post to go out later.
---

Input: $ARGUMENTS

1. Extract the post text and a future ISO 8601 date-time with a UTC offset (for example `2027-01-15T09:00:00+05:30`). If the time is vague (for example "tomorrow morning"), ask for the exact time.
2. Call `list_accounts`. If there are no targets, offer `/social-connect` and stop.
3. Call `create_draft` with the targets and text, show the draft, and ask for confirmation.
4. On confirmation, call `schedule_post` with the draft ID and timestamp, then `get_post` and report each destination's state.

A running worker delivers scheduled posts. Mention that the MCP or `socialkit-mcp --worker` must be running at delivery time.
