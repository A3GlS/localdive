# Integrations

localdive connects to agents through its MCP server, which any MCP client can start. Everything runs on the
user's machine; there is no account and no hosted relay.

- [Hermes Agent plugin](../../integrations/hermes/README.md): starts the MCP server from a plugin
  folder. The catalog draft is
  [plugin-catalog-localdive.yaml](../../integrations/hermes/plugin-catalog-localdive.yaml).
- [MCP clients](mcp-clients.md): ready-to-paste configs for Claude Desktop, Claude Code, Cursor,
  VS Code, Windsurf, Zed, Codex, OpenCode, Goose, Continue, LM Studio and Hermes Agent.
- [MCP registry entry](../../server.json): `io.github.EschatiaLabs/localdive`
  as an npm package over stdio, with the [vendored schema](../../integrations/mcp-registry/server.schema.json)
  used by the tests.
- [Presets](../../integrations/presets/): short setup guides for
  [Hermes Agent](../../integrations/presets/hermes.md),
  [Claude Desktop](../../integrations/presets/claude-desktop.md),
  [Ollama](../../integrations/presets/ollama.md),
  [LM Studio](../../integrations/presets/lm-studio.md),
  [llama.cpp](../../integrations/presets/llama-cpp.md) and
  [MLX](../../integrations/presets/mlx.md).
