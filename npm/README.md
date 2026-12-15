# localdive

localdive is the open source alternative to OpenAI Skydive. This package runs the localdive Python CLI from PyPI, pinned to the npm package version.

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) before using the launcher. It uses `pipx` as a fallback when uv is unavailable.

```sh
npx -y localdive setup
```

## MCP client config

```json
{
  "mcpServers": {
    "localdive": {
      "command": "npx",
      "args": ["-y", "localdive", "mcp"]
    }
  }
}
```

See the [localdive repository](https://github.com/EschatiaLabs/localdive) for installation options, voice, and the overlay.
