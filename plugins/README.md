# SocialKit MCP plugins for AI agents

Install SocialKit in Claude Code, Codex, Antigravity or OpenCode to connect social accounts, draft posts and schedule publication from a chat. Each plugin starts `npx -y socialkit-mcp --workspace`. Install Node.js 18+ and Python 3.12+ on the host. Install uv as well if you want the workspace’s additional LinkedIn browser tools. [MCP server requirements](../README.md#requirements) · [LinkedIn browser workspace](../README.md#linkedin-browser-workspace)

**Installation guides** · [Claude Code](#claude-code) · [Codex](#codex) · [Antigravity](#antigravity) · [OpenCode](#opencode)

## Social media commands

| Command | Example request | What the agent does |
| --- | --- | --- |
| `/social` | “Find the LinkedIn job alerts workflow.” | Searches the catalog by platform and task. Can also list connected accounts and their publishing targets. |
| `/social-connect` | “Connect my Facebook Page.” | Opens the OAuth flow for a provider and lists the available targets after consent. |
| `/social-post` | “Draft an Instagram carousel using these image URLs.” | Prepares the content and shows the destination for review before publishing. |
| `/social-schedule` | “Schedule this Threads post for Friday at 09:00 UTC.” | Confirms the time and destination, then queues the draft or uses the platform’s own scheduling controls where available. |

Use the command spelling for your host below. Configure provider credentials in `~/.social-mcp/.env` before connecting an account. To operate a signed-in website or mobile app, set up Chrome or an Appium device. [OAuth account setup](../README.md#connect-a-publishing-account) · [Web and mobile setup](../README.md#interactive-web-and-mobile-operations) · [Platform workflows](../docs/PLATFORM_CAPABILITIES.md)

## Claude Code

Register the marketplace and install the plugin from your terminal.

```bash
claude plugin marketplace add Itinerant18/social-media-mcp
claude plugin install socialkit@social-media-mcp
```

In Claude Code, try `/socialkit:social find Instagram Story polls`. Claude Code prefixes each command with `socialkit:`. To test from a local checkout, run `claude --plugin-dir ./plugins/claude-code`.

## Codex

Install the plugin from the SocialKit marketplace.

```bash
codex plugin marketplace add Itinerant18/social-media-mcp
codex plugin add socialkit@social-media-mcp
```

Open `/plugins` to enable SocialKit. Select a skill from `/skills` or type `$social` and your request. For development from this checkout, register the local marketplace with `codex plugin marketplace add ./`. [Codex plugin marketplace setup](https://developers.openai.com/plugins/build/plugins)

If you only need the MCP tools, register the standalone server with `codex mcp add socialkit -- npx -y socialkit-mcp`.

## Antigravity

From a checkout of this repository, install the bundled plugin.

```bash
agy plugin install ./plugins/antigravity
```

Type `/social` in the agent window, or manage the installation with `/plugin`. For a manual installation, copy `plugins/antigravity/` into `~/.gemini/config/plugins/` for the user or `.agents/plugins/` for one workspace. Validate the bundle with `agy plugin validate --strict --json ./plugins/antigravity`.

## OpenCode

Merge the SocialKit server entry into your OpenCode v2 configuration at `~/.config/opencode/opencode.json` or in the project's `opencode.json`. The bundled configuration uses `mcp.servers.socialkit`. [SocialKit configuration for OpenCode](opencode/opencode.jsonc) · [OpenCode MCP server settings](https://opencode.ai/docs/mcp-servers/)

From this repository, copy the command files into your OpenCode commands directory. For a project-only installation, use the project's `.opencode/commands/` instead. [OpenCode custom commands](https://opencode.ai/docs/commands/)

**Windows PowerShell**

```powershell
$commandsDir = Join-Path $env:USERPROFILE '.config/opencode/commands'
New-Item -ItemType Directory -Force -Path $commandsDir | Out-Null
Copy-Item -Path ./plugins/opencode/commands/*.md -Destination $commandsDir
```

**macOS and Linux**

```sh
mkdir -p ~/.config/opencode/commands
cp plugins/opencode/commands/*.md ~/.config/opencode/commands/
```

Run `opencode mcp list` to check the connection. In a session, try `/social find LinkedIn job alerts`.

## Rebuilding

Edit command descriptions and instructions in the [shared SocialKit skills](shared/skills/), then regenerate the plugin copies from the repository root.

```bash
python plugins/build.py
```
