# Hermes Agent

Hermes Agent can connect to localdive in two independent ways:

- Install the plugin, which starts the MCP server of your localdive installation.
- Add the MCP server to the Hermes configuration yourself.

The `hermes` model profile is a separate option. It selects a Nous Research Hermes model as localdive's brain and default decider, and works with or without Hermes Agent. In the default decision loop, the decider chooses actions and the language client writes replies and text to type.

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

## Hosted test mode

Hosted test mode sends model requests through an API. localdive aims to run fully local.

The recorded demo uses an isolated Hermes home and an isolated localdive configuration directory. NVIDIA Build is
an OpenAI-compatible provider at `https://integrate.api.nvidia.com/v1`. The harness stores `NVIDIA_API_KEY` as the
environment variable name in its localdive configuration. The key stays in the process environment. NVIDIA Build's
free trial endpoints are for testing and evaluation only. Do not send confidential or personal data.

The plugin MCP configuration explicitly forwards the desktop, consent and API variables to the localdive process:

```json
{
  "env": {
    "DISPLAY": "${DISPLAY}",
    "XDG_CONFIG_HOME": "${XDG_CONFIG_HOME}",
    "LOCALDIVE_HOSTED_CONSENT": "${LOCALDIVE_HOSTED_CONSENT}",
    "NVIDIA_API_KEY": "${NVIDIA_API_KEY}"
  }
}
```

Run the harness check from the repository root:

```sh
scripts/demo/hermes-hosted/run.sh --check
```

The HF Job runs `scripts/demo/hermes-hosted/run.sh --job` with `NVIDIA_API_KEY` passed as a Job secret. Hermes uses
the custom provider with `OPENAI_BASE_URL` and an in-process `OPENAI_API_KEY` alias. The script sets
`LOCALDIVE_HOSTED_CONSENT=1`, binds the app to `127.0.0.1`, and accepts a take only after both state gates pass.

### Local fallback take

On 2026-12-19 the remote routes were blocked (HF Jobs HTTP 402, Modal workspace spend limit) and this host has
no sudo for the full GUI stack. `run-local-fallback.sh` records the take locally on Xvfb :99 and drives
`localdive run --yolo` in an xterm pane. Chromium comes from the Playwright cache; xterm and libxcb-cursor0 come
from debs extracted into `.demo-packages` and are reached through `LD_LIBRARY_PATH`, because the Qt xcb plugin
needs libxcb-cursor0. The take is labelled "localdive CLI" and does not use Hermes. Models use inline NVIDIA
Build settings, because this checkout has no hosted nvidia preset.

```sh
scripts/demo/hermes-hosted/run.sh --check
bash scripts/demo/hermes-hosted/run-local-fallback.sh
```

As of 02:11 on 2026-12-19 the NVIDIA vision endpoint returned 503 for image payloads, so the gated take did not
pass. Re-probe the vision endpoint with one image payload before re-running. The run record is in
`RUNS.md` next to the published media.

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

It checks the two package files and runs the security scan of Hermes.
