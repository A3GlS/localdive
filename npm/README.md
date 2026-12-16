# localdive

> Want to support us? For sponsorship inquiries: **[founders@eschatialabs.com](mailto:founders@eschatialabs.com?subject=Sponsorship%20inquiry%3A%20localdive)**. We also accept GPU sponsorships.

localdive is the fully local, free and open source alternative to OpenAI Skydive. This package runs the matching localdive Python CLI wheel from its GitHub release.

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
