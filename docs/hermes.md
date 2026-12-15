# Hermes Agent

Hermes Agent can connect to localdive in two independent ways:

- Install the native plugin to register 12 localdive tools.
- Start localdive as an MCP server and add it to Hermes.

The `hermes` model profile is a separate option. It selects a Nous Research Hermes model as localdive's brain and default decider, and works with or without Hermes Agent. In the default decision loop, the decider chooses actions and the language client writes replies and text to type.

## Requirements

- Hermes Agent 0.23.0 or newer.
- localdive installed on the same machine.
- A configured local model runtime and the OS permissions described in [install](install.md).

Install localdive from GitHub until PyPI is published:

```sh
uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
localdive setup
localdive setup --yes
localdive doctor
```

## Native plugin

From the root of a localdive clone, copy the plugin and enable it:

```sh
cp -r integrations/hermes ~/.hermes/plugins/localdive
hermes plugins enable localdive
hermes plugins list
```

The plugin loads `localdive.api` lazily. If the package is missing, tool calls return a plain error with the install command. Successful calls return `{"ok": true, "result": ...}`. Failures return `{"ok": false, "error": "..."}`.

The catalog draft is `integrations/hermes/plugin-catalog-localdive.yaml`. Its commit SHA and version still need publication values. After the catalog entry is published, `hermes plugins install localdive` provides the catalog installation path.

## Plugin tools

| Hermes tool | Purpose |
|---|---|
| `localdive_screenshot` | Capture the screen and return image data and dimensions |
| `localdive_locate` | Find an element without clicking |
| `localdive_click` | Click a target or global coordinates |
| `localdive_type` | Type text, optionally into a target and with Enter |
| `localdive_keys` | Press a key or key combination |
| `localdive_scroll` | Scroll at the pointer or a target |
| `localdive_open` | Open an app, URL or file path |
| `localdive_point` | Draw a ring or box with an optional note |
| `localdive_say` | Speak through the local voice |
| `localdive_listen` | Record the microphone and return a transcript |
| `localdive_run_task` | Run a goal in Do or Show mode, or route it with `auto` |
| `localdive_status` | Report version, profile, stop, overlay and voice state |

Ask Hermes to take a screenshot or point at a safe target first. Risky actions use localdive's confirmation policy.

## MCP alternative

Merge this entry into `~/.hermes/config.yaml`:

```yaml
mcp_servers:
  localdive:
    command: "uvx"
    args: ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
    # After the first PyPI release:
    # args: ["localdive", "mcp"]
```

The command-line equivalent is:

```sh
hermes mcp add localdive --command uvx --args --from "localdive @ git+https://github.com/EschatiaLabs/localdive" localdive mcp
hermes mcp list
```

After the first PyPI release, the shorter MCP form is `uvx localdive mcp`.

## Use the Hermes model profile

This selects the Hermes brain and default decider, plus Deixis eyes, inside localdive:

```sh
localdive models pull hermes
localdive do "Open the download page and scroll to the summary" --profile hermes
```

The exact brain tag is `hermes3:8b`. It has no vision input in this profile, so Deixis supplies coordinates from screenshots.

## Validate a plugin checkout

```sh
hermes plugins validate integrations/hermes
```

The recorded validation checks the manifest, isolated registration, declared tools, core collisions and security scan. The plugin declares no hooks, middleware, settings or required environment variables.
