<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/svg/localdive-mark-on-dark.svg">
    <img src="docs/brand/svg/localdive-mark.svg" alt="localdive" width="96">
  </picture>
</p>

<h1 align="center">localdive</h1>

<p align="center"><strong>Audio computer use for Mac, Windows and Linux.</strong></p>

<p align="center">localdive is the open source alternative to OpenAI Skydive. You talk, it listens, looks at your screen, clicks and types, and talks back with local models on your own machine.</p>

<!-- mcp-name: io.github.EschatiaLabs/localdive -->
<!-- Restore the PyPI badge after the first PyPI release. -->
<p align="center">
<a href="https://localdive.mertkayacs.com"><img src="https://img.shields.io/badge/site-localdive.mertkayacs.com-176b58" alt="Site"></a>
<a href="https://www.apache.org/licenses/LICENSE-2.0"><img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="License"></a>
<a href="https://github.com/EschatiaLabs/localdive/actions/workflows/ci.yml"><img src="https://github.com/EschatiaLabs/localdive/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
<a href="https://github.com/EschatiaLabs/localdive/discussions"><img src="https://img.shields.io/badge/GitHub-Discussions-blue" alt="Discussions"></a>
</p>

<p align="center">
  <img src="docs/demo/localdive-show-me.gif" alt="Asked where to turn on dark mode, localdive draws a ring around the dark mode toggle" width="900">
</p>
<p align="center"><sub>Real-time recording on Linux, cropped: <code>localdive point "where do I turn on dark mode"</code> with Deixis-0.8B as the eyes.</sub></p>

## Quick start

Install and start [Ollama](https://ollama.com) 0.12.11 or newer for the default model profiles. The decider reads first-token logprobs. Then install localdive with one command.

### macOS and Linux

```sh
curl -fsSL https://localdive.mertkayacs.com/install.sh | sh
```

### Windows PowerShell

```powershell
irm https://localdive.mertkayacs.com/install.ps1 | iex
```

To install manually from GitHub instead:

```sh
uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

PyPI and `uvx localdive` arrive with the first PyPI release.

Review the recommended profile, approve its model downloads, then check the installation:

```sh
localdive setup
localdive setup --yes
localdive doctor
```

Try a first task:

```sh
localdive do "Open https://github.com/EschatiaLabs/localdive in my browser"
```

Read the [installation guide](docs/install.md) for OS permissions, X11 and Wayland notes, and installer options.

## What it does

- **Decision loop** picks each action with one forward pass and a probability. The optional brain writes replies, text to type and spoken status lines.
- **Do mode** carries out a task. It can click, type, scroll, drag, open apps and press keys.
- **Show me mode** points at the right control, draws a ring or box and explains the next step. It never clicks in this mode.
- **Voice** supports push-to-talk, local speech recognition, spoken replies and interruption.
- **MCP** gives other agents local screen, input and voice tools.
- **Hermes Agent plugin** exposes the same tools through a native plugin.

Start the overlay, voice input and global hotkeys with:

```sh
localdive up
```

Ask for guidance without automation:

```sh
localdive do "Show me where to change the wallpaper" --show
localdive point "the Save button"
```

Route one request to `act`, `show`, `answer` or `ask`:

```sh
localdive run "Show me where to change the wallpaper"
```

Read [Do and Show me](docs/modes.md), [voice](docs/voice.md) and [safety](docs/safety.md).

## How it works

localdive has four local parts. Each one is swappable, and you can use any subset:

1. **Voice, optional:** VoxCPM provides speech and voice cloning. The lighter sherpa-onnx path uses Kokoro or Piper to speak and Moonshine to listen. You can type instead.
2. **Deixis, the clicker and pointer:** sees the screen and points at or clicks the target.
3. **Decision model:** picks each action. Choose Deem-4B for English, Karar-4B for Turkish, Wähler-4B for German, a stock Qwen model or another model with logprobs.
4. **Language model, optional:** writes spoken or written answers, text to type and assistant replies.

Use all four as a voice assistant that works your computer, or run only the clicker (Deixis plus a decision model) from the CLI, an MCP client or Hermes.

For each action, localdive captures the screen and reads the OS accessibility tree. The decision model scores a short list of labeled actions in one forward pass, and localdive reads the probabilities from the first answer token. At or above `act_min_confidence`, localdive acts after the safety policy. Below it, localdive asks you. Accessible element boxes supply targets, with Deixis as the visual fallback. After each action, localdive checks for a screen change before the next decision.

The older language-model tool-call loop remains available with `--planner llm`. See [models](docs/models.md), [architecture](docs/architecture.md) and [configuration](docs/configuration.md).

## localdive and Skydive

This comparison uses the launch facts published on December 14, 2026. localdive is an independent project and has no affiliation with OpenAI.

| | localdive | OpenAI Skydive |
|---|---|---|
| Platforms | Windows, macOS, Linux | ChatGPT desktop app for macOS at launch |
| Price | Free, Apache-2.0 | Pro plans at $100 or $500 per month; Business Premium users are also eligible |
| Regions | No region lock | Pro rollout excludes the EEA, UK and Switzerland at launch |
| Models | A local decision model picks actions; language and grounding models handle words and targets | OpenAI GPT-6 family in the cloud |
| Screen and audio | Stay on your machine with local endpoints | Screen images and audio stream to OpenAI |
| Open source | Apache-2.0 | No source release is listed in the cited launch facts |
| MCP | Local MCP server, plus a Hermes Agent plugin | No MCP interface is listed in the cited launch facts |

The products make different trade-offs. See the [sourced comparison](docs/comparison.md) for other local and hosted alternatives.

## Models

Profiles in `src/localdive/models.toml` select a brain model and a grounding model. The brain model is also the default decider, so the decision loop needs no extra download. These tags are the values shipped in the code.

| Profile | Hardware guide | Brain and default decider | Eyes |
|---|---|---|---|
| `tiny` | CPU, 8 GB RAM | `qwen3.5:2b` | `mertkayacs/deixis-0.8b:q4_k_m` |
| `balanced` | 16 GB RAM | `qwen3.5:4b` | `mertkayacs/deixis-4b:q4_k_m` |
| `max` | 24 GB GPU or Apple Silicon with 32 GB RAM | `qwen3.5:27b` | `mertkayacs/deixis-4b:q4_k_m` |
| `hermes` | 16 GB RAM | `hermes3:8b` | `mertkayacs/deixis-4b:q4_k_m` |

```sh
localdive models list
localdive models pull balanced
```

You can also point the brain and eyes at any OpenAI-compatible server. A custom decider endpoint must return first-token logprobs. See [models](docs/models.md) and [configuration](docs/configuration.md) for endpoint, decider and adapter settings.

## Use it from your agent

Until the first PyPI release, start MCP with this command:

```sh
uvx --from "localdive @ git+https://github.com/EschatiaLabs/localdive" localdive mcp
```

After that release, `uvx localdive mcp` is the shorter form. An existing installation can run `localdive mcp` directly.

### Hermes Agent

Merge this entry into `~/.hermes/config.yaml`:

```yaml
mcp_servers:
  localdive:
    command: "uvx"
    args: ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
```

The native plugin is available from a clone of this repository:

```sh
cp -r integrations/hermes ~/.hermes/plugins/localdive
hermes plugins enable localdive
```

See the [Hermes guide](docs/hermes.md).

### Claude Desktop

Merge into `claude_desktop_config.json` and restart Claude Desktop:

```json
{
  "mcpServers": {
    "localdive": {
      "command": "uvx",
      "args": ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
    }
  }
}
```

### Cursor

Merge into `.cursor/mcp.json` in a project or `~/.cursor/mcp.json` for every project:

```json
{
  "mcpServers": {
    "localdive": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
    }
  }
}
```

### Codex

Merge into `~/.codex/config.toml`:

```toml
[mcp_servers.localdive]
command = "uvx"
args = ["--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
```

### OpenCode

Merge into `opencode.jsonc`:

```json
{
  "mcp": {
    "servers": {
      "localdive": {
        "type": "local",
        "command": ["uvx", "--from", "localdive @ git+https://github.com/EschatiaLabs/localdive", "localdive", "mcp"]
      }
    }
  }
}
```

Find the other clients and provider presets in [docs/integrations](docs/integrations/README.md), or read the [MCP guide](docs/mcp.md).

## Safety

- Screen text is untrusted data and cannot authorize a new task.
- Risky actions need confirmation unless you explicitly use `--yolo` or `--allow-risky`.
- `--dry-run` shows the planned actions without sending mouse or keyboard input.
- Escape twice, the Stop button or Ctrl+C stops the current task.
- Actions are recorded as JSONL on your machine.

## Privacy

No telemetry. No account. With local endpoints, screenshots, audio and model prompts stay on your computer. Installation and initial model downloads need network access. Choosing a remote model endpoint changes that boundary, as documented in [configuration](docs/configuration.md). MCP clients receive tool results, so a hosted agent has its own data path for screenshots and transcripts.

## Documentation

- [Install](docs/install.md)
- [Models](docs/models.md)
- [Voice](docs/voice.md)
- [Do and Show me](docs/modes.md)
- [Configuration](docs/configuration.md)
- [MCP](docs/mcp.md) and [Hermes Agent](docs/hermes.md)
- [Safety](docs/safety.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Comparison](docs/comparison.md)
- [Architecture](docs/architecture.md)
- [FAQ](docs/faq.md)

## Roadmap

See [ROADMAP.md](ROADMAP.md) for planned work and current platform limits.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md), browse [good first issues](https://github.com/EschatiaLabs/localdive/labels/good%20first%20issue), or join [GitHub Discussions](https://github.com/EschatiaLabs/localdive/discussions). Setup questions, hardware results and documentation fixes are welcome.

## FAQ

### Is there a free alternative to Skydive?

localdive is free and Apache-2.0 licensed. It uses models on your hardware, with no subscription or account. Your hardware, power and any separate model terms still apply.

### Does it work on Windows?

Yes. Standard Windows apps are supported. To control an elevated app, localdive must run in an elevated window too. The [installation guide](docs/install.md) explains the permission boundary.

### Which models does it need?

The default profiles use Qwen or Hermes as the brain and default decider, with Deixis eyes through Ollama. The decider reuses the brain model, so no extra download is needed. Voice uses sherpa-onnx models. You can configure another model served through an OpenAI-compatible endpoint.

### Does anything leave my computer?

With local endpoints, screen images, audio and prompts stay on your computer. localdive has no telemetry and needs no account. Installers and first-time model downloads use the network. Apps that localdive opens keep their own network behavior. MCP clients receive tool results, and a hosted client can forward them to its provider.

### Can Claude or Hermes use it?

Yes. Claude Desktop, Claude Code and Hermes Agent can connect through MCP. Hermes Agent also has a native 12-tool plugin. See [MCP](docs/mcp.md) and [Hermes](docs/hermes.md).

### How is it different from Clicky?

The open source Clicky repository is a macOS companion and tutor whose documented pipeline uses external services. localdive runs its model pipeline locally, supports Windows, macOS and Linux, offers Do and Show me modes, and exposes MCP and Hermes tools. This comparison concerns the Clicky repository, rather than the separate HeyClicky service.

### Does Linux work on Wayland?

X11 is fully supported. On Wayland, use an X11 session or XWayland and check `localdive doctor`. Native portal and ydotool backends are on the [roadmap](ROADMAP.md).

## Star history

[![Star history chart](https://api.star-history.com/svg?repos=EschatiaLabs/localdive&type=Date)](https://star-history.com/#EschatiaLabs/localdive&Date)

## Contributors

[![Contributors](https://contrib.rocks/image?repo=EschatiaLabs/localdive)](https://github.com/EschatiaLabs/localdive/graphs/contributors)

If localdive is useful, star the repository to bookmark it and help others find it.

## Built on

localdive uses [mss](https://github.com/BoboTiG/python-mss), [pynput](https://github.com/moses-palmer/pynput), [Pillow](https://python-pillow.org/), [httpx](https://www.python-httpx.org/), [Typer](https://typer.tiangolo.com/), [platformdirs](https://platformdirs.readthedocs.io/), the [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk), [NumPy](https://numpy.org/), [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx), [sounddevice](https://python-sounddevice.readthedocs.io/), [PySide6](https://www.qt.io/qt-for-python), [pyobjc](https://pyobjc.readthedocs.io/), [UI Automation for Windows](https://github.com/yinkaisheng/Python-UIAutomation-for-Windows), [Ollama](https://ollama.com/) and [uv](https://docs.astral.sh/uv/).

## License

Apache-2.0. Model weights and voice assets have their own licenses, listed with their sources in the model registry.

Made by [Eschatia Labs](https://eschatialabs.com).
