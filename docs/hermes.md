# Hermes Agent

Hermes Agent can connect to localdive in two independent ways:

- Install the plugin, which starts the MCP server of your localdive installation.
- Add the MCP server to the Hermes configuration yourself.

The `hermes` model profile is a separate option. It works with or without Hermes Agent. In the default decision loop, the decider chooses actions and the language client writes replies and text to type.

## Requirements

- Hermes Agent 1.0.0 or newer.
- localdive installed on the same machine.
- A configured local model runtime and the OS permissions described in [install](install.md).

Install localdive from GitHub:

```sh
uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
localdive setup
localdive setup --yes
localdive doctor
```

## Plugin

From the root of a localdive clone, copy the plugin and enable it:

```sh
cp -r integrations/hermes ~/.hermes/plugins/localdive
hermes plugins enable localdive
hermes plugins list
```

The plugin starts `localdive mcp` from your installation. It contains no Python code, so it cannot conflict with the packages of Hermes. The tools, the questions before risky actions and the fixes for common problems are in the [plugin README](../integrations/hermes/README.md).

The catalog draft is `integrations/hermes/plugin-catalog-localdive.yaml`. Its commit SHA and version still need publication values.

## MCP alternative

Merge this entry into `~/.hermes/config.yaml`:

```yaml
mcp_servers:
  localdive:
    command: "uvx"
    args: ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
```

The command-line equivalent is:

```sh
hermes mcp add localdive --command uvx --args --from "localdive @ git+https://github.com/EschatiaLabs/localdive" localdive mcp
hermes mcp list
```

## Use the Hermes model profile

The `hermes` profile needs three models. Download any you don't already have with the first command below:

- `hermes3:8b` writes replies and text to type.
- `qwen3.5:4b` chooses actions as the default decider.
- `mertkayacs/deixis-4b:q4_k_m` locates targets on screen.

```sh
localdive models pull hermes
localdive do "Open the download page and scroll to the summary" --profile hermes
```

Hermes has no vision input in this profile, so Deixis supplies coordinates from screenshots.

## Validate a plugin checkout

```sh
hermes plugins validate integrations/hermes
```

It checks the two package files and runs the security scan of Hermes.
