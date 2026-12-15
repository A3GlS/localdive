# Claude Code

Add localdive as a user-scope MCP server:

```sh
claude mcp add --transport stdio --scope user localdive -- uvx --from "localdive @ git+https://github.com/EschatiaLabs/localdive" localdive mcp
```

After the first PyPI release, use:

```sh
claude mcp add --transport stdio --scope user localdive -- uvx localdive mcp
```

With localdive installed on PATH (`uv tool install localdive` or `pip install localdive`), use:

```sh
claude mcp add --transport stdio --scope user localdive -- localdive mcp
```

Without `--scope` the entry is local to the current project and stored in `~/.claude.json`. With
`--scope project`, Claude Code writes `.mcp.json` at the project root so the team shares it.
Remove the entry with `claude mcp remove localdive --scope user`. List configured servers with
`claude mcp list`.

Docs: https://code.claude.com/docs/en/mcp
