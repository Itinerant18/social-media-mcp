# SocialKit MCP

Connect your AI agent to your social accounts. SocialKit is a single-user [Model Context Protocol](https://modelcontextprotocol.io) server that talks directly to the social platforms: connect accounts with browser OAuth, draft and review posts, publish to several destinations, schedule for later, and check per-destination delivery receipts.

Supported platforms: **LinkedIn, Instagram, Facebook Pages, Threads and X**.

Works with any stdio MCP client. Ready-made plugins add slash commands for **Claude Code, Codex, Antigravity and OpenCode**.

- npm: [`socialkit-mcp`](https://www.npmjs.com/package/socialkit-mcp)
- Plugins: [`plugins/`](plugins/README.md)

## Requirements

- **Node.js 18+** for the npm launcher (it creates a private Python runtime on first run), **uv** for the LinkedIn browser tools, or **Python 3.12+** to run from source.
- A developer app for each platform you want to connect (see [Platform setup](#platform-setup)).
- The callback port `8765` free on loopback while connecting an account.

## Quick start

### 1. Install

```bash
npx -y socialkit-mcp --workspace
```

Or install it globally:

```bash
npm install -g socialkit-mcp
socialkit-mcp --workspace
```

`npx socialkit-mcp --worker` runs the delivery worker without an agent. `npx socialkit-mcp --connect linkedin` starts a browser connection. To include browser-based LinkedIn tools such as job search, launch `npx socialkit-mcp --workspace` instead (requires [uv](https://docs.astral.sh/uv/getting-started/installation/)).

<details>
<summary>Run from source instead (Python 3.12+ and uv)</summary>

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```
</details>

### 2. Configure the server

Create `~/.social-mcp/.env` (used by npm and global installs) or `.env` beside `server.py`, starting from [`.env.example`](.env.example):

```dotenv
SOCIAL_MCP_CALLBACK_BASE=http://127.0.0.1:8765
LINKEDIN_CLIENT_ID=...
LINKEDIN_CLIENT_SECRET=...
```

- `SOCIAL_MCP_CALLBACK_BASE` is the origin registered with the provider. Use HTTPS for hosted providers and route `/oauth/callback/*` on that origin to `http://127.0.0.1:8765` on this computer. The default loopback HTTP origin works for providers and app modes that allow it. Threads requires a named HTTPS host ([Meta's local HTTPS example](https://github.com/fbsamples/threads_api)).
- Register the **exact** redirect URI in each developer app. Ask the agent to call `list_platforms`, or run `socialkit-mcp` and call it, to see the URI per provider (for example `https://social.example.com/oauth/callback/linkedin`).
- On Windows, credentials are encrypted with the current user's DPAPI key. On other systems, set `SOCIAL_MCP_ENCRYPTION_KEY` to a Fernet key:
  ```bash
  python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
  ```

### 3. Add it to your agent

#### Claude Code

```text
/plugin marketplace add Itinerant18/social-media-mcp
/plugin install socialkit@social-media-mcp
```

Then run `/socialkit:social` in a session. Slash commands: `/socialkit:social`, `/socialkit:social-connect`, `/socialkit:social-post`, `/socialkit:social-schedule`.

#### Codex

```bash
codex plugin marketplace add Itinerant18/social-media-mcp
codex plugin add socialkit@social-media-mcp
```

Enable it from `/plugins` in a session. Skills are available from `/skills` (or `$social`).

#### Antigravity

From a checkout of this repository:

```bash
agy plugin install ./plugins/antigravity
```

Or copy `plugins/antigravity/` into `~/.gemini/config/plugins/` (global) or `.agents/plugins/` (workspace). Manage it from `/plugin`; commands are `/social`, `/social-connect`, `/social-post`, `/social-schedule`.

#### OpenCode

Merge [`plugins/opencode/opencode.jsonc`](plugins/opencode/opencode.jsonc) into `~/.config/opencode/opencode.json`, then copy the commands:

```powershell
Copy-Item plugins\opencode\commands\*.md "$env:USERPROFILE\.config\opencode\commands\"
```

OpenCode reloads commands live; `/social` is then available in the TUI.

#### Any other MCP client (Cursor, Cline, Windsurf, VS Code, custom)

Register a stdio server with this JSON shape:

```json
{
  "mcpServers": {
    "socialkit": {
      "command": "npx",
      "args": ["-y", "socialkit-mcp", "--workspace"]
    }
  }
}
```

### 4. Connect an account

Ask your agent to **connect your LinkedIn account**, or run:

```bash
npx socialkit-mcp --connect linkedin
```

Open the consent link in a browser, approve access, then ask the agent to list accounts. You should see a target such as `linkedin:<member-id>`.

- A consent link is single-use and expires in **10 minutes**. Complete it while the originating agent process is running.
- If the browser shows "127.0.0.1 refused to connect", run the `--connect` command on the computer that receives the callback.
- Use `list_platforms` to check which credentials are configured and `list_accounts` for connected targets.

## Platform setup

| Provider and eligible target | App settings and callback path | Publishing in this version |
| --- | --- | --- |
| Facebook Page | Set `FACEBOOK_CLIENT_ID` and `FACEBOOK_CLIENT_SECRET`. Enable Facebook Login and grant `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`. Register `/oauth/callback/facebook`. [Pages API](https://developers.facebook.com/docs/pages-api/posts/) | Text or one hosted image on Pages where the user can create content. |
| Instagram professional account | Set `INSTAGRAM_CLIENT_ID` and `INSTAGRAM_CLIENT_SECRET` to the Facebook Login app credentials. Link the Instagram account to a Facebook Page. Grant `pages_show_list`, `pages_read_engagement`, `instagram_basic`, `instagram_content_publish`. Register `/oauth/callback/instagram`. [Instagram publishing](https://developers.facebook.com/documentation/instagram-platform/content-publishing) | One public JPEG URL with an optional caption. The provider fetches the image. |
| Threads profile | Set `THREADS_CLIENT_ID` and `THREADS_CLIENT_SECRET` to the **Threads** credentials in the Meta app. Grant `threads_basic` and `threads_content_publish`. Register `/oauth/callback/threads`. [Threads authorization](https://developers.facebook.com/documentation/threads/get-started/get-access-tokens-and-permissions) | Text or one hosted image. |
| X account | Set `X_CLIENT_ID` and `X_CLIENT_SECRET` for a confidential web app with OAuth 2.0 user authentication, write access, and API access to read the current user and create posts. Register `/oauth/callback/x`. The server uses S256 PKCE and requests `tweet.read tweet.write users.read offline.access`. [X user access tokens](https://docs.x.com/fundamentals/authentication/oauth-2-0/user-access-token) | Text. |
| LinkedIn member | Set `LINKEDIN_CLIENT_ID` and `LINKEDIN_CLIENT_SECRET`. Enable **Sign In with LinkedIn using OpenID Connect** and **Share on LinkedIn**. Grant `openid profile w_member_social`. Register `/oauth/callback/linkedin`. [LinkedIn sharing](https://learn.microsoft.com/en-us/linkedin/consumer/integrations/self-serve/share-on-linkedin) | Personal text posts, articles, JPEG/PNG images and reshares. Choose public or connections-only visibility. |

For Facebook Login for Business, put the user-access-token configuration ID in `FACEBOOK_CONFIG_ID` or `INSTAGRAM_CONFIG_ID` and grant the table's permissions in that configuration. A shared Meta app can supply both platforms' client IDs and secrets. Development mode and app review affect which users can grant permissions. Start with an eligible account that has a role on your app.

## Agent tools

| Tool | Result |
| --- | --- |
| `list_platforms`, `connect_account`, `list_accounts` | Inspect setup, start consent, and discover named publishing targets. |
| `create_draft` | Save content against one or more connected targets. A stable `request_key` deduplicates draft creation. Use separate drafts for different content or media requirements. |
| `create_linkedin_draft` | LinkedIn-specific draft: text, article URL, JPEG/PNG image, reshare, title/description and audience. |
| `publish_post`, `schedule_post` | Queue an existing draft once. For scheduling, provide an ISO 8601 timestamp with offset, for example `2027-01-15T09:00:00+05:30`. |
| `get_post`, `list_posts` | Read each destination's state, provider ID and error detail. Stored timestamps are Unix seconds. |
| `cancel_post` | Cancel draft or queued destinations. |
| `disconnect_account` | Remove local credentials for a target. Use the provider's connected-app settings to revoke its OAuth grant. |
| `linkedin_member_profile` | Verify the LinkedIn OAuth connection and return the member's ID, name and picture. |
| `linkedin_edit_post`, `linkedin_delete_post` | Replace the commentary of, or delete, a published LinkedIn destination by local post ID. |

For example, ask **"Draft 'Our winter collection is here' for my Facebook Page and LinkedIn profile. Show me the destinations and copy."** When ready, ask **"Publish that draft and check each destination for its provider post ID."**

## Scheduling and delivery

A running MCP process delivers queued posts. To deliver while your agent is closed, keep a separate worker running under the same operating-system account and environment:

```powershell
python server.py --worker
# or
npx socialkit-mcp --worker
```

Queued work survives restarts and runs when a worker is available. A published destination has a provider receipt. A failed destination has an explicit rejection or local setup error. An uncertain destination may already have published, so check the social account before creating another draft. An interrupted in-flight delivery becomes uncertain after 30 minutes. Workers share a SQLite queue and claim each destination atomically.

## LinkedIn browser workspace

The normal launcher exposes publishing tools. The browser workspace adds LinkedIn member, company, people search, feed, inbox, outreach, and jobs operations to that same MCP connection. It includes job search, job detail and application-link lookup, saved jobs, save/dismiss job, Easy Apply form review, and Easy Apply submission. It also exposes the browser server's other tools directly with a `browser_` prefix, alongside the existing `social_` publishing tools.

```bash
python -m pip install -r requirements-linkedin.txt
npx socialkit-mcp --workspace
```

The first browser operation may open a LinkedIn login window. Sign in there, or run `uvx mcp-server-linkedin==4.32.0 --login` once beforehand. The browser login is separate from the LinkedIn OAuth connection used for publishing. Set `CHROME_PATH` to use a specific Chrome installation. To use this mode in an MCP client configuration, add `--workspace` to the existing `socialkit-mcp` arguments.

Search and read operations do not submit applications. Easy Apply form inspection can save a draft of answers; application submission sends the reviewed answers. Messaging, connection invitations, job dismissal, and applications should be used only when explicitly requested. Browser operations depend on LinkedIn's current page structure and the signed-in account's access. Company Page publishing, organization analytics, and versioned feed APIs for comments and reactions require additional LinkedIn products or scopes. The member app currently uses `openid profile w_member_social`. [LinkedIn access](https://learn.microsoft.com/en-us/linkedin/shared/authentication/getting-access) · [Comments API permissions](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/comments-api)

## Security and local data

- Accounts and posts live under `~/.social-mcp` by default. Use `SOCIAL_MCP_DATA_DIR` to choose another private directory.
- Credentials are encrypted at rest (Windows DPAPI, or Fernet with `SOCIAL_MCP_ENCRYPTION_KEY`). Draft text, target names and receipts stay in the local SQLite database.
- Client secrets live only in your local environment file. They are never returned by the tools.
- X refreshes its token on demand, Threads can renew an unexpired token, and LinkedIn refresh depends on the app's entitlement. Reconnect after a grant expires or is revoked.
- Provider API calls are HTTPS-only, with no redirects and bounded response sizes.

## Development

```bash
python -m unittest discover -v
```

The tests launch a real MCP stdio client, exercise the local OAuth callback and encrypted storage, and simulate each platform's responses. They cover concurrent delivery claims, duplicate requests, cancellation and ambiguous provider responses. Live OAuth and publishing require your provider apps and account consent.

Regenerate the per-host plugin copies after editing `plugins/shared/skills/`:

```bash
python plugins/build.py
```

[RESEARCH.md](RESEARCH.md) contains the reference-architecture source analysis.

## License

[MIT](LICENSE)
