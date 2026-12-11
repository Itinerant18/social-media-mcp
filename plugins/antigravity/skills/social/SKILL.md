---
name: social
description: Show connected social media accounts and platform configuration. Use when the user asks which social accounts are connected or wants to post but you need to know the available targets.
---

Use the SocialKit MCP tools:

1. Call `list_platforms` to show which providers have app credentials.
2. Call `list_accounts` to show connected publishing targets.
3. Present a short table of platform, connected account names, and exact target strings.
4. If nothing is connected, offer to run `/social-connect` for a platform.
