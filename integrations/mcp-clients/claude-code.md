# Claude Code

Add localdive as a user-scope MCP server:

```sh
claude mcp add --transport stdio --scope user localdive -- uvx --from "localdive @ git+https://github.com/EschatiaLabs/localdive" localdive mcp
```

With localdive installed on PATH using either source command below, use the installed form:

```sh
uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
pipx install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

```sh
claude mcp add --transport stdio --scope user localdive -- localdive mcp
```

Without `--scope` the entry is local to the current project and stored in `~/.claude.json`. With
`--scope project`, Claude Code writes `.mcp.json` at the project root so the team shares it.
Remove the entry with `claude mcp remove localdive --scope user`. List configured servers with
`claude mcp list`.

Docs: https://code.claude.com/docs/en/mcp
