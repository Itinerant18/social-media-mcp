---
title: Privacy Policy
permalink: /privacy/
---

# Privacy Policy

Last updated: December 14, 2026

SocialKit MCP ("the app", "we") is a local, single-user Model Context Protocol server distributed at [github.com/Itinerant18/social-media-mcp](https://github.com/Itinerant18/social-media-mcp) and [npmjs.com/package/socialkit-mcp](https://www.npmjs.com/package/socialkit-mcp). This policy explains what data the app handles and why.

## Summary

- The app runs entirely on your computer. It has no backend and no developer-operated servers.
- It stores your social account credentials and drafts locally, encrypted where supported.
- Content leaves your computer only when you publish or schedule it, and then only to the social platform you choose.
- We do not collect analytics, show ads, profile you, or sell data.

## Data the app processes

- **Account data returned by providers:** account IDs, display names or usernames, Page names, access tokens, refresh tokens and expiry times.
- **Content you create:** post text, image URLs, LinkedIn image bytes, article links, titles and descriptions, reshare URNs, audience settings.
- **Delivery data:** local post IDs, per-destination states, provider post IDs, error details and timestamps.
- **Configuration:** the client IDs and secrets you put in `.env`, the callback origin, and media or data directory paths.
- **Runtime files:** a private Python virtual environment under `~/.social-mcp/runtime`, created by the npm launcher.

## Where data is stored

- `~/.social-mcp/social.sqlite3` (or `SOCIAL_MCP_DATA_DIR`): accounts, drafts and deliveries. Credentials are encrypted with Windows DPAPI, or with Fernet when `SOCIAL_MCP_ENCRYPTION_KEY` is set.
- `.env` files: client IDs and secrets, stored in plain text on disk under your control.
- Media files you place in the media directory stay where you put them. LinkedIn drafts snapshot image bytes into the local database.
- Nothing is uploaded to the developer.

## When data is shared

Only with the social platforms you connect, through their APIs, and only when you ask the app to connect an account, publish, schedule, edit or delete a post, or read your profile:

- Meta Platforms (Facebook, Instagram, Threads)
- LinkedIn (Microsoft)
- X Corp

Their handling of your data is governed by their own privacy policies. The app requests only the scopes needed for the features you use (`openid profile w_member_social` for LinkedIn, `pages_*` and `instagram_*` for Meta, `tweet.read tweet.write users.read offline.access` for X).

## What the app does not do

- No analytics, tracking, advertising, profiling, or sale of data.
- No collection of data from people who have not installed it.
- No access to your social data beyond the scopes you approve.

## Retention

Local data stays until you delete it. Tokens are kept so accounts stay connected; drafts and receipts stay until you remove them.

## Your choices

See [Data Deletion](/data-deletion/) for how to disconnect accounts, revoke access and delete local data.

## Security

Credentials are encrypted at rest where the platform supports it, provider calls are HTTPS-only, and the OAuth callback listener binds to loopback. No method is completely secure; keep your device and data directory private.

## Children

The app is not directed to children under 13, or the minimum age in your country.

## Changes

We may update this policy. The date above changes and the new version appears at this URL.

## Contact

Questions about this policy: [itinerant018@gmail.com](mailto:itinerant018@gmail.com)
