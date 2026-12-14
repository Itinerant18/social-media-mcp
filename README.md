# SocialKit MCP — Social Media MCP Server for AI Agents

SocialKit is a local Model Context Protocol (MCP) server for drafting, publishing and scheduling social media posts on LinkedIn, Instagram, Facebook Pages, Threads and X (Twitter). An AI agent can also search Threads posts, moderate Instagram comments, or find a workflow in the signed-in LinkedIn, Instagram, Facebook or Threads app.

- **Connect an AI client** using the [npm quick start](#quick-start) or the [Claude Code, Codex, Antigravity and OpenCode plugin guide](https://github.com/Itinerant18/social-media-mcp/blob/main/plugins/README.md).
- **Find a supported action** in the [MCP tool reference](#agent-tools) or the [social media platform capability guide](https://github.com/Itinerant18/social-media-mcp/blob/main/docs/PLATFORM_CAPABILITIES.md).
- **Publish from an account** using the [OAuth setup by platform](#platform-setup) and [scheduled post delivery guide](#scheduling-and-delivery).

## Quick start

### Requirements

Install **Node.js 18 or later** with npm and **Python 3.12 or later** on the computer running the MCP client. On first launch, `npx` downloads SocialKit and the launcher uses your installed Python to create a private virtual environment and install its dependencies. If the client cannot find Python, set `SOCIAL_MCP_PYTHON` to the full path of the interpreter. [SocialKit on npm](https://www.npmjs.com/package/socialkit-mcp)

### Add SocialKit to an MCP client

Use this launch command in any client that can start a local MCP server over standard input and output (stdio).

```bash
npx -y socialkit-mcp
```

In Claude Desktop and other clients that use an `mcpServers` configuration, add the following entry and reload the client. [Local MCP server configuration](https://modelcontextprotocol.io/docs/develop/connect-local-servers)

```json
{
  "mcpServers": {
    "socialkit": {
      "command": "npx",
      "args": ["-y", "socialkit-mcp"]
    }
  }
}
```

For a global installation, run `npm install -g socialkit-mcp` and use `socialkit-mcp` as the client command with no arguments.

VS Code uses a `servers` object in `mcp.json`. OpenCode has its own config format. The bundled plugins start SocialKit with `--workspace` and add commands for connecting accounts, drafting posts and scheduling them. [VS Code MCP configuration](https://code.visualstudio.com/docs/agent-customization/mcp-servers) · [SocialKit plugin installation](https://github.com/Itinerant18/social-media-mcp/blob/main/plugins/README.md)

### Try a search before connecting an account

Ask your agent **“Find the Instagram Story poll workflow and show me which devices I can use.”** The agent can call `list_social_capabilities` with `{"platform":"instagram","query":"poll"}`. Look for `instagram.stories.stickers` in the results. In the plugin workspace the same tool is named `social_list_social_capabilities`. Catalog searches work before sign-in.

### Connect a publishing account

1. Create a developer app for the platform you want to publish to. Copy its credentials into `~/.social-mcp/.env`, or into `.env` beside `server.py` when running from source. Use the variables for that provider. [Environment file example](https://github.com/Itinerant18/social-media-mcp/blob/main/.env.example) · [Provider settings and scopes](#platform-setup)
2. Set `SOCIAL_MCP_CALLBACK_BASE` to the origin that receives the OAuth redirect. Ask the agent to call `list_platforms` and register the **exact** `redirect_uri` it reports in the developer app. The default listener uses `http://127.0.0.1:8765`. For a named HTTPS origin, route `/oauth/callback/*` to that listener. Threads requires a named HTTPS host. [Threads local HTTPS example](https://github.com/fbsamples/threads_api)
3. On macOS or Linux, generate a Fernet key once and save it as `SOCIAL_MCP_ENCRYPTION_KEY` in that environment file. Run `python3 -c "import base64, secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"` to generate it. Keep the same key for future sessions. Windows uses the current user's DPAPI key by default.
4. Restart the MCP server to load the settings. Ask the agent **“Connect my LinkedIn account”**, or run the terminal command below. Open the single-use consent link within ten minutes and keep the process running until the callback completes.

```bash
npx -y socialkit-mcp --connect linkedin
```

Ask the agent to list connected accounts. A target such as `linkedin:<member-id>` is the identifier to use for drafts. If the browser reports that loopback refused the connection, run `--connect` on the computer that receives the callback and check that the configured listener port is available.

## Platform setup

| Provider and eligible target | App settings and callback path | Publishing in this version |
| --- | --- | --- |
| Facebook Page | Set `FACEBOOK_CLIENT_ID` and `FACEBOOK_CLIENT_SECRET`. Enable Facebook Login and grant `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`. Register `/oauth/callback/facebook`. [Pages API](https://developers.facebook.com/docs/pages-api/posts/) | Text or one hosted image on Pages where the user can create content. |
| Instagram professional account | Set `INSTAGRAM_CLIENT_ID` and `INSTAGRAM_CLIENT_SECRET` to the Facebook Login app credentials. Link the Instagram account to a Facebook Page. Grant `pages_show_list`, `pages_read_engagement`, `instagram_basic`, `instagram_content_publish`. Register `/oauth/callback/instagram`. [Instagram publishing](https://developers.facebook.com/documentation/instagram-platform/content-publishing) | Public JPEGs, Reels, carousels and eligible business account Stories. Meta fetches media from your HTTPS URLs. |
| Threads profile | Set `THREADS_CLIENT_ID` and `THREADS_CLIENT_SECRET` to the **Threads** credentials in the Meta app. Grant `threads_basic` and `threads_content_publish`. Register `/oauth/callback/threads`. [Threads authorization](https://developers.facebook.com/documentation/threads/get-started/get-access-tokens-and-permissions) | Text, hosted photos and videos, and ordered carousels. |
| X account | Set `X_CLIENT_ID` and `X_CLIENT_SECRET` for a confidential web app with OAuth 2.0 user authentication, write access, and API access to read the current user and create posts. Register `/oauth/callback/x`. The server uses S256 PKCE and requests `tweet.read tweet.write users.read offline.access`. [X user access tokens](https://docs.x.com/fundamentals/authentication/oauth-2-0/user-access-token) | Text. |
| LinkedIn member | Set `LINKEDIN_CLIENT_ID` and `LINKEDIN_CLIENT_SECRET`. Enable **Sign In with LinkedIn using OpenID Connect** and **Share on LinkedIn**. Grant `openid profile w_member_social`. Register `/oauth/callback/linkedin`. [LinkedIn sharing](https://learn.microsoft.com/en-us/linkedin/consumer/integrations/self-serve/share-on-linkedin) | Personal text posts, article links, JPEG/PNG images and reshares. Choose public or connections-only visibility. |

For Facebook Login for Business, put the user-access-token configuration ID in `FACEBOOK_CONFIG_ID` or `INSTAGRAM_CONFIG_ID` and grant the table's permissions in that configuration. A shared Meta app can supply both platforms' client IDs and secrets. Development mode and app review affect which users can grant permissions. Start with an eligible account that has a role on your app.

## Agent tools

In workspace mode, SocialKit prefixes these tool names with `social_`. The default stdio server exposes the names below directly.

| Tool | Result |
| --- | --- |
| `list_social_capabilities` | Search by platform and keyword, page through results, and get a stable operation ID, possible surfaces, dedicated shortcuts and known retirements. |
| `open_social_operation`, `inspect_social_operation` | Open the relevant site or installed app and read its current controls. Request a screenshot for visual features. |
| `act_on_social_operation`, `close_social_operation` | Click, type, scroll, drag or use an attachment control. Inspect after each input to verify its effect. Close the session when finished. |
| `create_meta_media_draft` | Save an Instagram or Threads media draft. Each item has a kind (`image` or `video`) and a public HTTPS URL. Choose `feed`, `carousel`, `reel` or `story` as appropriate. |
| `list_meta_posts`, `list_meta_comments` | Read published Page, Threads or Instagram posts, or read replies on Threads and comments on Instagram. Use the returned cursor for the next page. |
| `search_threads_posts`, `get_threads_insights` | Search by keyword, tag, date, author and media type, or read profile and post metrics. |
| `reply_to_instagram_comment`, `set_meta_comment_visibility` | Reply to an Instagram comment, or hide and unhide comments on Instagram and top-level replies on Threads. |
| `list_platforms`, `connect_account`, `list_accounts` | Inspect setup, start consent, and discover named publishing targets. |
| `create_draft` | Save content against one or more connected targets. A stable `request_key` deduplicates draft creation. Use separate drafts for different content or media requirements. |
| `create_linkedin_draft` | Prepare a member post with text, an article link, a JPEG or PNG, or a reshare. Choose the audience. |
| `publish_post`, `schedule_post` | Queue an existing draft once. For scheduling, provide an ISO 8601 timestamp with offset, for example `2027-01-15T09:00:00+05:30`. |
| `get_post`, `list_posts` | Read each destination's state, provider ID and error detail. Stored timestamps are Unix seconds. |
| `cancel_post` | Cancel draft or queued destinations. |
| `disconnect_account` | Remove local credentials for a target. Use the provider's connected-app settings to revoke its OAuth grant. |
| `linkedin_member_profile` | Verify the LinkedIn OAuth connection and return the member's ID, name and picture. |
| `linkedin_edit_post`, `linkedin_delete_post` | Replace the commentary of, or delete, a published LinkedIn destination by local post ID. |

For example, ask **"Draft 'Our winter collection is here' for my Facebook Page and LinkedIn profile. Show me the destinations and copy."** When ready, ask **"Publish that draft and check each destination for its provider post ID."**

For additional API access, call `connect_account` with the desired `access` list and complete consent. Instagram accepts `comments`. Threads accepts `comments`, `search` and `insights`. Configure the corresponding permissions in your provider app, including the login configuration when using Facebook Login for Business. Public Threads search requires Meta's approval. [Instagram comment moderation](https://developers.facebook.com/documentation/instagram-platform/comment-moderation/) · [Threads keyword search](https://developers.facebook.com/documentation/threads/keyword-search) · [Threads insights](https://developers.facebook.com/documentation/threads/insights)

## Interactive web and mobile operations

For example, ask **“Find the Instagram Story poll operation”** or **“Search Facebook Marketplace for a desk near me.”** An agent can call `list_social_capabilities` with `{"platform":"instagram","query":"poll"}`, then open `instagram.stories.stickers` on the configured device. On web, an optional `target_url` can start at a specific post, conversation or profile on the selected platform.

| Surface | Setup |
| --- | --- |
| Web | Install Google Chrome or set `CHROME_PATH` to a Chromium executable. SocialKit opens a visible browser with a dedicated profile for each platform under `SOCIAL_MCP_DATA_DIR/browser`. Sign in there on first use. OAuth and this browser have separate account sessions. |
| Android | Install the social app on a device or emulator paired to an Appium server with the UiAutomator2 driver. Set `SOCIAL_MCP_APPIUM_URL` and optionally `SOCIAL_MCP_DEVICE_UDID`. |
| iPhone or iPad | Use the installed app and an Appium server on a Mac with the XCUITest driver set up for that device. Use the same URL and device settings. Messenger workflows open Messenger and the Instagram Edits workflow opens Edits. |

Use a loopback HTTP address such as `http://127.0.0.1:4723` or a trusted HTTPS Appium endpoint. Keep the requested app in the foreground. The account owner handles sign-in, identity checks, system pickers and device permissions on the browser or device. [Appium setup](https://appium.io/docs/en/latest/quickstart/)

Start each step with `inspect_social_operation`. Pass its one-use `observation_id` and the session ID to `act_on_social_operation`. A web control can be selected with `{"kind":"click","role":"button","name":"Save"}`. A mobile control can be selected by accessibility ID or by a point on the screenshot, such as `{"kind":"tap","point":{"x":0.5,"y":0.75}}`. Inspect the next screen for confirmation. Web uploads read files within `SOCIAL_MCP_MEDIA_DIR`. For a requested export, use the site's download control and then the `save_download` action to save the file under `SOCIAL_MCP_DATA_DIR/downloads`.

An interactive operation opens the provider’s website or mobile app. The controls available there depend on the signed-in account, region, app version and device. Some workflows also require an external service, such as a streaming partner for LinkedIn Live. Known retired features include a reason and source in discovery. [LinkedIn, Threads, Instagram and Facebook workflows](https://github.com/Itinerant18/social-media-mcp/blob/main/docs/PLATFORM_CAPABILITIES.md)

## Scheduling and delivery

The MCP server delivers queued posts while it is running. To deliver while your AI client is closed, keep a worker running under the same operating-system account with the same data directory and encryption settings.

```bash
npx -y socialkit-mcp --worker
```

From a source checkout, use `python server.py --worker`. Restart the server and any standalone worker after upgrading.

Queued work survives restarts and runs when a worker is available. A published destination has a provider receipt. A failed destination has an explicit rejection or local setup error. An uncertain destination may already have published, so check the social account before creating another draft. An interrupted in-flight delivery becomes uncertain after 30 minutes. Workers share a SQLite queue and claim each destination atomically.

## LinkedIn browser workspace

The default launcher exposes the catalog, interactive operations and provider API tools. The workspace adds dedicated LinkedIn member, company, people search, feed, inbox, outreach and jobs tools with the `browser_` prefix. Jobs tools cover search, details, application links, saved jobs, dismissal, Easy Apply form review and submission. The workspace continues serving the `social_` tools if the optional LinkedIn server cannot start.

Install uv so the launcher can find `uvx`, then use the workspace command in your client. [uv installation guide](https://docs.astral.sh/uv/getting-started/installation/)

```bash
npx -y socialkit-mcp --workspace
```

The first browser operation may open a LinkedIn login window. Sign in there, or run `uvx mcp-server-linkedin==4.32.0 --login` once beforehand. The browser login is separate from the LinkedIn OAuth connection used for publishing. Set `CHROME_PATH` to use a specific Chrome installation. To use this mode in an MCP client configuration, add `--workspace` to the existing `socialkit-mcp` arguments.

Search and read operations do not submit applications. Easy Apply form inspection can save a draft of answers; application submission sends the reviewed answers. Messaging, connection invitations, job dismissal, and applications should be used only when explicitly requested. Browser operations depend on LinkedIn's current page structure and the signed-in account's access. Company Page publishing, organization analytics, and versioned feed APIs for comments and reactions require additional LinkedIn products or scopes. The member app currently uses `openid profile w_member_social`. [LinkedIn access](https://learn.microsoft.com/en-us/linkedin/shared/authentication/getting-access) · [Comments API permissions](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/comments-api)

## Security and local data

- Accounts and posts live under `~/.social-mcp` by default. Use `SOCIAL_MCP_DATA_DIR` to choose another private directory.
- Credentials are encrypted at rest (Windows DPAPI, or Fernet with `SOCIAL_MCP_ENCRYPTION_KEY`). Draft text, target names and receipts stay in the local SQLite database.
- Client secrets live only in your local environment file. They are never returned by the tools.
- X refreshes its token on demand, Threads can renew an unexpired token, and LinkedIn refresh depends on the app's entitlement. Reconnect after a grant expires or is revoked.
- Provider API calls are HTTPS-only, with no redirects and bounded response sizes.

## Privacy and data deletion

- [Privacy Policy](https://itinerant18.github.io/social-media-mcp/privacy/)
- [Data deletion instructions](https://itinerant18.github.io/social-media-mcp/data-deletion/)
- [Data deletion request template](https://itinerant18.github.io/social-media-mcp/data-deletion-request/)

SocialKit runs locally: account credentials and drafts stay under `~/.social-mcp`, encrypted at rest, and nothing is sent to a developer-operated server. Content goes to a social platform only when you publish it.

## Development

### Run the MCP server from source

From a repository checkout, run `python -m venv .venv` with Python 3.12 or later. Activate it with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on macOS and Linux. Then install the dependencies.

```bash
python -m pip install -r requirements.txt
```

In your client's stdio settings, use the virtual environment's **absolute Python path** as the command and the **absolute path to `server.py`** as its argument. For the LinkedIn workspace, install `requirements-linkedin.txt` and use `linkedin_workspace.py` as the entry point.

### Test the MCP tools over stdio

Run the feature suite from the activated environment.

```bash
python -m unittest -v test_mcp_features
```

A real stdio MCP client discovers and calls every SocialKit server tool. The suite checks OAuth consent links, drafts, per-target publish receipts, scheduling, cancellation, editing, deletion, search, insights and moderation using disposable accounts and simulated provider responses. It checks every catalog entry and exercises open, inspect, act, inspect and close on each advertised surface using fixture screens. Retired workflows must return their documented error. A newly advertised SocialKit tool without a successful scenario fails the suite.

### Test with a live provider account

Live provider checks are opt-in. Set `SOCIAL_MCP_LIVE_CASES` to a JSON file and run the same command. The [live test case example](tests/live_example.json) checks the Instagram login screen in English. To test an account feature, give its operation ID, surface and steps. Each step waits for the specified visible text in `expect` and can perform one `action` from the MCP action schema. End with an observation that confirms the requested outcome. The test executes those actions on the real service. Use a test account for writes. Web cases use a temporary Chrome profile and can allow time for manual sign-in with `wait_seconds`. Native cases use the configured Appium device and its current account.

```powershell
$env:SOCIAL_MCP_LIVE_CASES = "tests/live_example.json"
python -m unittest -v test_mcp_features.LiveFeatureTests
```

On macOS and Linux use `SOCIAL_MCP_LIVE_CASES=tests/live_example.json python -m unittest -v test_mcp_features.LiveFeatureTests`. A live result covers only the selected steps on the tested account.

To check the combined plugin workspace, install `requirements-linkedin.txt` and uv, set `SOCIAL_MCP_TEST_WORKSPACE=1`, and run the feature suite. This checks the catalog's LinkedIn shortcuts against the tools the workspace advertises, then calls the LinkedIn server's local session status tool. Account-specific LinkedIn jobs, messaging and application outcomes require separate live scenarios.

### Run the full test suite

Run all repository tests, including adapter, OAuth callback, storage and device protocol checks.

```bash
python -m unittest discover -v
```

The tests launch a real MCP stdio client, exercise the local OAuth callback and encrypted storage, and simulate each platform's responses. They cover concurrent delivery claims, duplicate requests, cancellation and ambiguous provider responses. Live OAuth and publishing require your provider apps and account consent.

Regenerate the per-host plugin copies after editing `plugins/shared/skills/`:

```bash
python plugins/build.py
```

For the design background on account consent and per-destination delivery, see the [social publishing MCP architecture notes](https://github.com/Itinerant18/social-media-mcp/blob/main/RESEARCH.md).

## License

[MIT](LICENSE)
