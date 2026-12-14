---
title: Data Deletion
permalink: /data-deletion/
---

# How to delete your data

Last updated: December 14, 2026

SocialKit MCP stores everything on your own computer. The developer holds no server-side copy, so deleting your data means removing local files and revoking access at the social platforms.

## 1. Disconnect an account from the app

Ask your agent to **"disconnect my LinkedIn account"** (the `disconnect_account` tool), or remove the target from your MCP configuration. This deletes the stored credentials for that target from the local vault.

## 2. Revoke the app's access at each provider

- **LinkedIn:** Settings & Privacy → Data privacy → Permitted services → remove the app. (Also under Sign in & security → Third-party applications.)
- **Meta (Facebook, Instagram, Threads):** Accounts Center or Facebook Settings → Apps and websites → remove the app.
- **X:** Settings → Security and account access → Apps and sessions → Connected apps → revoke access.

## 3. Delete all local data

Windows (PowerShell):

```powershell
Remove-Item -Recurse -Force "$env:USERPROFILE\.social-mcp"
```

macOS / Linux:

```bash
rm -rf ~/.social-mcp
```

This removes the SQLite database (accounts, drafts, receipts) and the npm launcher's Python runtime. If you set `SOCIAL_MCP_DATA_DIR`, delete that directory instead.

## 4. Delete media files

Remove images from the media directory (default `media/` beside `server.py`) or from `SOCIAL_MCP_MEDIA_DIR`. LinkedIn draft images stored in the database are removed in step 3.

## 5. Delete published content on the platforms

Posts you already published live on the social platform. Edit or delete them there, or use the app's LinkedIn edit/delete tools. Deleting local data does not remove them.

## 6. Clear the npm cache (optional)

The published package contains no user data. To clear cached copies:

```bash
npm cache clean --force
```

## What is not stored

The developer operates no server that holds your data. Deleting the directory above and revoking provider access removes everything.

## Requests and questions

If you need help with a deletion request, email [itinerant018@gmail.com](mailto:itinerant018@gmail.com) with the subject "Data deletion", or use the [data deletion request template](/data-deletion-request/). We aim to respond within 30 days.
