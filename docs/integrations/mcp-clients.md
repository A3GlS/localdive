# MCP clients

localdive ships an MCP server over stdio: `localdive mcp`. Every client below starts that command
as a local process on the user's machine. There is no hosted relay and no account.

The snippets in this folder run the source package with `uvx --from`, so nothing has to be
installed globally. When localdive is already on PATH after either source install below, replace
the `uvx` form with the installed form:

```sh
uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
pipx install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

| Runs from | Command | Args |
|-----------|---------|------|
| Source on `main` | `uvx` | `--from`, `localdive @ git+https://github.com/EschatiaLabs/localdive`, `localdive`, `mcp` |
| Release pinned by the npm package | `npx` | `-y`, `localdive`, `mcp` |
| Installed version on `PATH` | `localdive` | `mcp` |

For OpenCode and Zed, which take one command array, the installed form is
`["localdive", "mcp"]`. For Goose, `cmd: localdive` and `args: [mcp]`.

Screen, input and voice tools need `localdive setup` on the same machine. The status tool reports
whether the setup, models and overlay are ready.

| Client | Where the snippet goes | Snippet |
|--------|------------------------|---------|
| Claude Desktop | `claude_desktop_config.json` in the Claude config folder | `claude-desktop.json` |
| Claude Code | no file; one `claude mcp add` command | `claude-code.md` |
| Cursor | `.cursor/mcp.json` in a project, or `~/.cursor/mcp.json` | `cursor.json` |
| VS Code (Copilot) | `.mcp.json` at the workspace root, or `~/.copilot/mcp-config.json` | `vscode.json` |
| Windsurf (Cascade) | `~/.config/devin/mcp_config.json`, or the editor's `~/.codeium/windsurf/mcp_config.json` | `windsurf.json` |
| Zed | `settings.json` | `zed.json` |
| Codex | `~/.codex/config.toml` | `codex.toml` |
| OpenCode | `opencode.jsonc` | `opencode.json` |
| Goose | `~/.config/goose/config.yaml` | `goose.yaml` |
| Continue | `~/.continue/config.yaml`, or `.continue/mcpServers/localdive.yaml` | `continue.yaml` |
| LM Studio | `mcp.json`, from Program > Install > Edit mcp.json | `lm-studio.json` |
| Hermes Agent | `~/.hermes/config.yaml` | `hermes-agent.yaml` |

## Claude Desktop

The config folder is `~/Library/Application Support/Claude/` on macOS,
`~/.config/Claude/` on Linux and `%APPDATA%\Claude\` on Windows. Merge the `mcpServers` entry into
`claude_desktop_config.json` and restart Claude Desktop.

Docs: https://modelcontextprotocol.io/docs/develop/connect-local-servers

## Claude Code

See `claude-code.md` for the command. The default scope is local to the project; `--scope user`
makes the server available in every project and `--scope project` writes `.mcp.json`.

Docs: https://code.claude.com/docs/en/mcp

## Cursor

Put the entry in `.cursor/mcp.json` inside the project, or in `~/.cursor/mcp.json` for every
project. The current format requires `type: "stdio"` for a local command.

Docs: https://docs.grok.com/build/agents-window/mcp

## VS Code

Use a native Copilot destination: `.mcp.json` at the workspace root, or the Copilot user file
`~/.copilot/mcp-config.json`. Both take a top-level `mcpServers` object. `.vscode/mcp.json` uses the
older `servers` shape and is not the file to create.

Docs: https://code.visualstudio.com/docs/copilot/chat/mcp-servers

## Windsurf

Cascade reads `~/.config/devin/mcp_config.json` (`%AppData%/devin/mcp_config.json` on Windows) and
opens it from its MCP menu. The editor's own discovery also reads
`~/.codeium/windsurf/mcp_config.json`; enable the windsurf source under
`chat.mcp.discovery.enabled` to pick that file up.

Docs: https://docs.devin.ai/windsurf/plugins/cascade/mcp

## Zed

Merge the `context_servers` entry into `settings.json`, or add a local server from
Settings > AI > MCP Servers. `env` can stay empty.

Docs: https://zed.dev/docs/ai/mcp

## Codex

Merge the `[mcp_servers.localdive]` table into `~/.codex/config.toml`.

Docs: https://developers.openai.com/codex/mcp

## OpenCode

In the current config format the server goes under `mcp.servers`, not directly under `mcp`.
Merge the `mcp` object into `opencode.jsonc`.

Docs: https://opencode.ai/docs/mcp-servers/

## Goose

Merge the `extensions` entry into `~/.config/goose/config.yaml`.

Docs: https://goose-docs.ai/docs/getting-started/using-extensions

## Continue

Use the entry in `~/.continue/config.yaml`, or save it as
`.continue/mcpServers/localdive.yaml` in the workspace. A standalone file also needs the metadata
fields `name`, `version` and `schema: v1`.

Docs: https://docs.continue.dev/customize/deep-dives/mcp

## LM Studio

Open the Program tab, choose Install > Edit mcp.json, and add the entry to `mcpServers`. LM Studio
follows the same notation as Cursor.

Docs: https://lmstudio.ai/docs/app/mcp

## Hermes Agent

Merge the `mcp_servers` entry into `~/.hermes/config.yaml`. The same result is available from the
CLI: `hermes mcp add localdive --command uvx --args --from "localdive @ git+https://github.com/EschatiaLabs/localdive" localdive mcp`.

Docs: https://hermes-agent.nousresearch.com/docs/user-guide/features/mcp
