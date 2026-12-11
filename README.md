# Social Media MCP

A single-user MCP server for an AI agent on your computer. Connect accounts through browser OAuth, review drafts, publish to several destinations, schedule posts, and check delivery receipts. The server talks directly to the social platforms. See [the WoopSocial source analysis](RESEARCH.md) for the reference architecture and the REA findings.

## Connect your first account

1. Open the private `.env` file beside `server.py`. On a fresh checkout, copy `.env.example` to `.env`. Set the client ID and secret for one platform from your own developer app.
2. Set `SOCIAL_MCP_CALLBACK_BASE` to your registered HTTPS origin, such as `https://social.example.com`. Route `/oauth/callback/*` on that origin to `http://127.0.0.1:8765` on this computer. A local hostname with trusted TLS and a reverse proxy also works for browser redirects if the provider accepts that hostname. The default loopback HTTP origin is usable for providers and app modes that permit it. Threads requires a named HTTPS host. [Meta's local HTTPS example](https://github.com/fbsamples/threads_api)
3. Register the **exact** callback URI from the table below in the developer app. For example, for LinkedIn with the origin above, register `https://social.example.com/oauth/callback/linkedin`. Keep the proxy running through consent.
4. Start a fresh Codex session after saving the settings. Ask **“Use social-media-local to connect my LinkedIn account.”** Open the returned link, sign in to the provider, and approve access. Return to the same agent and ask **“List my connected accounts.”** You should see a target such as `linkedin:<member-id>`.

The server is registered in Codex on this machine as `social-media-local`. Use `list_platforms` to check which credentials have been supplied and see the exact redirect URI for each provider. Keep client secrets in the local environment file. The agent gets the consent URL and account identifiers.

| Provider and eligible target | App settings and callback path | Publishing in this version |
| --- | --- | --- |
| Facebook Page | Set `FACEBOOK_CLIENT_ID` and `FACEBOOK_CLIENT_SECRET`. Enable Facebook Login and grant `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`. Register `/oauth/callback/facebook`. [Pages API](https://developers.facebook.com/docs/pages-api/posts/) | Text or one hosted image on Pages where the user can create content. |
| Instagram professional account | Set `INSTAGRAM_CLIENT_ID` and `INSTAGRAM_CLIENT_SECRET` to the Facebook Login app credentials. Link the Instagram account to a Facebook Page. Grant `pages_show_list`, `pages_read_engagement`, `instagram_basic`, `instagram_content_publish`. Register `/oauth/callback/instagram`. [Instagram publishing](https://developers.facebook.com/documentation/instagram-platform/content-publishing) | One public JPEG URL with an optional caption. The provider fetches the image. |
| Threads profile | Set `THREADS_CLIENT_ID` and `THREADS_CLIENT_SECRET` to the **Threads** credentials in the Meta app. Grant `threads_basic` and `threads_content_publish`. Register `/oauth/callback/threads`. [Threads authorization](https://developers.facebook.com/documentation/threads/get-started/get-access-tokens-and-permissions) | Text or one hosted image. |
| X account | Set `X_CLIENT_ID` and `X_CLIENT_SECRET` for a confidential web app with OAuth 2.0 user authentication, write access, and API access to read the current user and create posts. Register `/oauth/callback/x`. The server uses S256 PKCE and requests `tweet.read tweet.write users.read offline.access`. [X user access tokens](https://docs.x.com/fundamentals/authentication/oauth-2-0/user-access-token) | Text. |
| LinkedIn member | Set `LINKEDIN_CLIENT_ID` and `LINKEDIN_CLIENT_SECRET`. Enable **Sign In with LinkedIn using OpenID Connect** and **Share on LinkedIn**. Grant `openid profile w_member_social`. Register `/oauth/callback/linkedin`. [LinkedIn sharing](https://learn.microsoft.com/en-us/linkedin/consumer/integrations/self-serve/share-on-linkedin) | Personal text posts, articles, JPEG/PNG images and reshares. Choose public or connections-only visibility. |

For Facebook Login for Business, put the user-access-token configuration ID in `FACEBOOK_CONFIG_ID` or `INSTAGRAM_CONFIG_ID` and grant the table's permissions in that configuration. A shared Meta app can supply both platforms' client IDs and secrets. Development mode and app review affect which users can grant permissions. Start with an eligible account that has a role on your app.

## Work with posts

If the browser shows “127.0.0.1 refused to connect” after consent, run
`python server.py --connect linkedin` from this project on the computer that will receive the callback.
This opens the system browser after binding the callback port. Keep the process running until the browser confirms connection.
The printed local start link can initiate a fresh ten-minute consent attempt for up to one hour.
The account is saved to the same store the MCP uses.

## LinkedIn workspace

Use `linkedin-workspace` in a fresh Codex chat for one connection to the browser and publishing tools. For example, ask **“Find my saved jobs and summarize three that match my background”** or **“Draft a connections-only LinkedIn post sharing this article and show me the preview.”**

| Workflow | Available tools on the combined connection |
| --- | --- |
| People and network | Browser tools for your profile, person profiles, people search, sidebar suggestions and connection invitations. |
| Companies and feed | Company search, profiles, employees, company posts, member feed and post search. |
| Inbox | List, search, read and archive conversations. Send a message or reply to a specified conversation. |
| Jobs | Search and read listings, inspect apply URLs, save or dismiss jobs, list saved jobs and inspect or submit supported Easy Apply forms. |
| Browser account | Check saved-session status and close the managed session. The browser uses its own LinkedIn login. |
| OAuth member | List targets and call `social_linkedin_member_profile` for a live identity check. |
| Publishing | Use `social_create_linkedin_draft`, review with `social_get_post`, then publish, schedule or cancel. Receipts are per destination. |
| Published posts | `social_linkedin_edit_post` and `social_linkedin_delete_post` take a local post ID and the exact LinkedIn target. The original draft stays in history and the delivery records the change. These calls use the versioned LinkedIn Posts API and require provider access for the operation. [Posts API](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api) |

For an image draft, put a JPEG or PNG of up to 5 MiB in `media` beside `server.py`, or set `SOCIAL_MCP_MEDIA_DIR` to your chosen image directory. Pass its relative filename as `image_file`. The draft saves the image bytes so a scheduled post survives changes to the original file. Article drafts accept `article_url`, `title` and `description`. For a repost, pass a share or UGC post URN in `reshare_urn`. Set `audience` to `CONNECTIONS` or `PUBLIC`.

The two sessions have separate sign-ins. If the browser has no saved session, use `uvx --offline mcp-server-linkedin==4.32.0 --login` and sign in through its browser window. Publishing uses the OAuth account connected to the local server. Browser confirmation requirements for outreach and job applications still apply. Company Page publishing, organization analytics, and the versioned feed APIs for comments and reactions require additional LinkedIn products or scopes. The member app currently uses `openid profile w_member_social`. [LinkedIn access](https://learn.microsoft.com/en-us/linkedin/shared/authentication/getting-access) · [Comments API permissions](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/comments-api)

On a new machine, install `requirements-linkedin.txt` in the publishing environment and install uv. Run `uvx mcp-server-linkedin==4.32.0 --help` once to populate the package cache. Register the absolute path to `linkedin_workspace.py` with that environment's Python executable as a stdio MCP server. The combined server loads the cached browser package offline. Set `CHROME_PATH` in its environment to use a specific Chrome installation.

| Agent tool | Result |
| --- | --- |
| `list_platforms`, `connect_account`, `list_accounts` | Inspect setup, start consent, and discover named publishing targets. |
| `create_draft` | Save content against one or more connected targets. A stable `request_key` deduplicates draft creation. Use separate drafts for different content or media requirements. |
| `publish_post`, `schedule_post` | Queue an existing draft once. For scheduling, provide an ISO 8601 timestamp with offset, for example `2027-01-15T09:00:00+05:30`. |
| `get_post`, `list_posts` | Read each destination's state, provider ID and error detail. Stored timestamps are Unix seconds. |
| `cancel_post` | Cancel draft or queued destinations. |
| `disconnect_account` | Remove local credentials for a target. Use the provider's connected-app settings to revoke its OAuth grant. |

For example, ask **“Draft ‘Our winter collection is here’ for my Facebook Page and LinkedIn profile. Show me the destinations and copy.”** When ready, ask **“Publish that draft and check each destination for its provider post ID.”**

A running MCP process delivers queued posts. To deliver while your agent is closed, keep a separate worker running under the same operating-system account and environment:

```powershell
python server.py --worker
```

Queued work survives restarts and runs when a worker is available. A published destination has a provider receipt. A failed destination has an explicit rejection or local setup error. An uncertain destination may already have published. Check the social account before creating another draft. An interrupted in-flight delivery becomes uncertain after 30 minutes. Workers share a SQLite queue and claim each destination atomically.

## Agent plugins

Ready-made plugins for Claude Code, Codex, Antigravity and OpenCode bundle this MCP with slash commands (`/social`, `/social-connect`, `/social-post`, `/social-schedule`). See [plugins/README.md](plugins/README.md) for per-host install steps.

In Claude Code, install from the marketplace in one step:

```text
/plugin install socialkit --marketplace Itinerant18/social-media-mcp
```

## Install on another machine or agent

With Node.js 18 or newer, install from npm. The launcher creates a private Python runtime on first use and needs Python 3.12 or newer on the machine:

```bash
npm install -g socialkit-mcp
socialkit-mcp
```

Or run it without a global install:

```bash
npx -y socialkit-mcp
```

Register it with any stdio MCP client:

```json
{
  "mcpServers": {
    "social-media": {
      "command": "npx",
      "args": ["-y", "socialkit-mcp"]
    }
  }
}
```

For npm and global installs, keep `.env` in `~/.social-mcp/.env` (or `SOCIAL_MCP_DATA_DIR`). `npx socialkit-mcp --worker` runs the delivery worker, and `npx socialkit-mcp --connect linkedin` starts a browser connection.

Without npm, use Python 3.12 or newer. In PowerShell, from the project directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
codex mcp add social-media-local -- (Resolve-Path .\.venv\Scripts\python.exe).Path (Resolve-Path .\server.py).Path
```

For another stdio MCP client, use the absolute Python executable as the command and the absolute path to `server.py` as its only argument. The OAuth callback listener binds to loopback and starts when you call `connect_account`. A consent link is single-use and expires in ten minutes. Complete it while the originating agent process is running.

Accounts and posts live under `~/.social-mcp` by default. Use `SOCIAL_MCP_DATA_DIR` to choose another private directory. Windows encrypts account credentials with the current user's DPAPI key. On other systems, generate a Fernet key once with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` and store it in `SOCIAL_MCP_ENCRYPTION_KEY`. Keep that key available to both MCP and worker processes. Draft text, target names, and post receipts are stored in the local database. X refreshes its token on demand, Threads can renew an unexpired token, and LinkedIn refresh depends on the app's entitlement. Reconnect after a grant expires or is revoked.

## Verification

Run `python -m unittest discover -v` from the project directory. The tests launch a real MCP stdio client, exercise the local OAuth callback and encrypted storage, and simulate each platform's responses. They cover concurrent delivery claims, duplicate requests, cancellation, and ambiguous provider responses. Live OAuth and publishing require your provider apps and account consent.
