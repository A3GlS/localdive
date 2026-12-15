# Troubleshooting

Start with the checks that match your problem:

```sh
localdive doctor
localdive doctor --voice
localdive version
localdive models list
localdive config show
```

Include your OS, display server, Python version, model runtime and redacted doctor output when asking for help.

## Doctor output

Each line starts with `OK` or `FIX`. An `OK` line can still explain an optional missing component or a permission boundary. Read the detail and the `Fix:` text after it.

| Check | Meaning and next step |
|---|---|
| `Python` | Requires Python 3.11 or newer. |
| `Operating system` | Reports `win32`, `darwin` or `linux`. |
| `Display` | Linux only. Reports X11, Wayland with X11 input limits, or no display. |
| `Windows input` | Reports standard or elevated permissions. Match the target app's elevation. |
| `Screen Recording` | macOS screen capture permission. Grant it to the host app. |
| `Accessibility` | macOS input and hotkey permission. Grant it to the host app. |
| `macOS permissions` | Appears when pyobjc is unavailable. Install the full package. |
| `Runtime ...` | A local server responded and returned its model list. |
| `Local runtime` | No supported server responded. Start Ollama or another local OpenAI-compatible server. |
| `Model brain` | Checks the configured brain tag against Ollama's model list. Pull the active profile when missing. |
| `Model eyes` | Checks the configured eyes tag against Ollama's model list. Pull the active profile when missing. |
| `Configuration` | The profile or config file could not be loaded. Run `localdive setup` or repair the TOML. |
| `MCP` | The required MCP SDK is installed. Reinstall when this fails. |
| `Overlay` | Checks the PySide6 import and Qt startup when a display is available. Reports missing system libraries with an install hint. |
| `Voice runtime` | sherpa-onnx is installed, or the optional `voice` extra is reported as missing. |
| `Voice` | `--voice` found a missing voice dependency. |
| `Microphone` | Lists detected input devices. Connect a device and grant microphone permission when empty. |
| `Audio latency` | Reports a short real recording round trip in milliseconds. |
| `Audio devices` | PortAudio, a driver or a permission failed. Read the included error. |

The model checks compare tags with Ollama. For LM Studio, llama.cpp, mlx-vlm, vLLM or a custom endpoint, verify the model identifier in that server's own model list.

## `localdive` is not found

Open a new shell after installation. Check that uv's tool bin directory is on `PATH`, usually `$HOME/.local/bin` on macOS and Linux or `$env:USERPROFILE\.local\bin` on Windows.

Reinstall from GitHub if the tool is missing:

```sh
uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

## Setup does not download models

`localdive setup` only recommends a profile and prints the pulls. Approve them with:

```sh
localdive setup --yes
```

If the command says Ollama is missing, install and start Ollama, then repeat it. To select a profile manually, run `localdive models pull balanced` or another name from `localdive models list`.

## No local runtime is detected

Check the expected loopback endpoint:

- Ollama: port `11434`.
- LM Studio: port `1234`.
- llama.cpp or mlx-vlm: port `8080`.
- vLLM: port `8000`.

Only one runtime can be detected at a shared port. For a server on another port, set `brain.base_url` and `eyes.base_url` in the configuration. Confirm that each model identifier matches the server exactly.

## macOS permission failures

Open **System Settings > Privacy & Security** and check Screen Recording, Accessibility and Microphone for the app that starts localdive. Microphone is optional for text tasks. Quit and reopen the host app after changing permissions, then rerun the doctor.

## Windows input fails for one app

Check whether that app runs as administrator. A standard localdive process cannot control an elevated target. Use an elevated PowerShell window for localdive only when the target requires it.

## Linux display problems

For X11, confirm that `DISPLAY` is set inside the desktop session. For Wayland, use an X11 session or XWayland. A headless SSH session has no screen or input desktop by default. Native Wayland backends remain on the roadmap.

## Overlay or voice dependencies are missing

The full installer includes both extras. Reinstall with:

```sh
uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

A base installation can add the relevant extra through its package manager. Use `ui` for PySide6 and `voice` for sherpa-onnx plus sounddevice.

### Pointing without `localdive up`

`localdive point` and `localdive do ... --show` open a temporary pointer when Qt and a display are available. The final pointer remains visible for three seconds. In a headless session, these commands print the target coordinates and target box when available. They also print ``Run `localdive up` to see the pointer on screen.``

### Qt system library failures

A warning that names `libEGL.so.1` means PySide6 is installed and its Linux system libraries are incomplete. On Debian and Ubuntu, install the missing library with:

```sh
apt install libegl1
```

For another Qt library or platform plugin error, install the Qt system libraries for your OS and check the display settings in the warning. `localdive do` and `localdive point` continue without the overlay after the warning. `localdive up` exits with the same warning because it needs Qt. `localdive doctor` reports the error and its fix on the `Overlay` line.

## Audio errors

Run `localdive doctor --voice`. Check that the microphone has input channels, the host app has permission and PortAudio is available to sounddevice. On macOS, restart the host after granting Microphone access. Typed tasks do not need a microphone.

## MCP actions are refused

A risky action needs an overlay confirmation, MCP elicitation or an explicit risk override. Upgrade or configure the client to support elicitation. Use `localdive mcp --allow-risky` only when you accept every action allowed by the task.

For `point`, `say` or `listen`, check `status` and the doctor. Pointing needs an attached overlay. Speech and listening need an attached voice runtime and their assets.

## Get more help

Use [GitHub Discussions](https://github.com/EschatiaLabs/localdive/discussions) for setup questions. Open a bug report with reproduction steps and redacted diagnostics. Use private vulnerability reporting for security issues, following [SECURITY.md](../SECURITY.md).
