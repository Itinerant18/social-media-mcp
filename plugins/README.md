# SocialKit plugins

Slash-command plugins that bundle the `socialkit-mcp` server for four agent hosts.

The MCP server is what holds the social media tools. Each plugin declares it and adds
slash commands (`/social`, `/social-connect`, `/social-post`, `/social-schedule`) that
drive those tools from the agent window.

Use `/social` with a request such as “find the LinkedIn job alerts workflow” or “show the stickers available for my Instagram Story.” The command searches the operation catalog and uses the available API, browser or device tools. Media drafts can include carousels, Reels and Stories. [Account and device setup](../README.md#interactive-web-and-mobile-operations)

Once a plugin is installed and enabled, type `/` in the agent window to see its
commands. Typing a command sends a prompt; it does not toggle the MCP server at
runtime. Enable or disable the plugin itself from the host's plugin manager.

Keep provider configuration in `~/.social-mcp/.env` (or beside `server.py`):

```
LINKEDIN_CLIENT_ID=...
LINKEDIN_CLIENT_SECRET=...
SOCIAL_MCP_CALLBACK_BASE=https://your-origin.example
```

## Claude Code

```bash
claude plugin marketplace add Itinerant18/social-media-mcp
claude plugin install socialkit@social-media-mcp
```

Or load the folder directly for a session:

```bash
claude --plugin-dir ./plugins/claude-code
```

Then run `/socialkit:social` in a session.

## Codex

```bash
codex plugin marketplace add Itinerant18/social-media-mcp
codex plugin add socialkit@social-media-mcp
```

Or add a local marketplace while developing:

```bash
codex plugin marketplace add ./ --sparse .agents/plugins
```

Then use `/plugins` to enable it and `/skills` (or `$social`) to invoke the skills.

## Antigravity

```bash
agy plugin install ./plugins/antigravity
```

Or copy `plugins/antigravity/` into `~/.gemini/config/plugins/` (global) or
`.agents/plugins/` (workspace). Validate with:

```bash
agy plugin validate --strict --json ./plugins/antigravity
```

Then type `/social` in the agent window, or manage it from `/plugin`.

## OpenCode

Merge `plugins/opencode/opencode.jsonc` into `~/.config/opencode/opencode.json` and
copy the commands:

```powershell
Copy-Item plugins\opencode\commands\*.md "$env:USERPROFILE\.config\opencode\commands\"
```

OpenCode reloads commands live; then `/social`, `/social-connect`, `/social-post`
and `/social-schedule` are available in the TUI.

## Rebuilding

The per-host `skills/` and OpenCode `commands/` are generated from
`shared/skills/`:

```bash
python plugins/build.py
```
