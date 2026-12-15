# Install localdive

localdive supports Windows, macOS and Linux. Python 3.11 or newer is required. The default profiles also need [Ollama](https://ollama.com) running on the same machine.

## One-line install

The installer installs [uv](https://docs.astral.sh/uv/) when it is missing. It then checks PyPI and installs `localdive[all]`. Until the first PyPI release, it installs directly from GitHub.

### macOS and Linux

```sh
curl -fsSL https://localdive.mertkayacs.com/install.sh | sh
```

The script uses the official uv installer at `https://astral.sh/uv/install.sh` and supports macOS and Linux through POSIX `sh`.

### Windows

Open PowerShell and run:

```powershell
irm https://localdive.mertkayacs.com/install.ps1 | iex
```

The script uses the official uv PowerShell installer at `https://astral.sh/uv/install.ps1`.

Both scripts print `localdive setup` as the next command. If your shell cannot find `localdive`, open a new shell or add uv's tool bin directory to `PATH`. The usual location is `$HOME/.local/bin` on macOS and Linux, and `$env:USERPROFILE\.local\bin` on Windows.

## Manual install

Install uv, then install every optional extra directly from GitHub:

```sh
uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

PyPI and `uvx localdive` arrive with the first PyPI release.

The `all` extra includes the PySide6 overlay, sherpa-onnx voice support, sounddevice and the platform frameworks. The base package includes the CLI, MCP server, local runtime clients, screen capture, actions and agent loop.

## Install a local path or wheel

`LOCALDIVE_SPEC` overrides the package source. Use a local project path, a wheel path or another requirement string accepted by `uv tool install`.

macOS and Linux:

```sh
LOCALDIVE_SPEC="$PWD/dist/localdive-0.1.0-py3-none-any.whl" sh scripts/install.sh
```

Windows PowerShell:

```powershell
$env:LOCALDIVE_SPEC = "$PWD\dist\localdive-0.1.0-py3-none-any.whl"
& .\scripts\install.ps1
```

Remove the environment variable after a local test if you want later installs to use the normal package source.

## Set up models

Start Ollama before using a default profile. Review the profile and exact `ollama pull` commands that localdive recommends:

```sh
localdive setup
```

Approve those commands and save the profile:

```sh
localdive setup --yes
```

`setup` downloads only the brain and eyes models from Ollama. The default decider reuses the brain model, so the decision loop needs no extra download. Voice assets download through the sherpa-onnx registry when the voice code first needs them. You can also choose a profile yourself:

```sh
localdive models list
localdive models pull balanced
```

Finish with:

```sh
localdive doctor
localdive version
```

## macOS permissions

Grant permissions to the app that starts localdive, such as Terminal, iTerm or your agent host. Use these System Settings paths:

1. **System Settings > Privacy & Security > Screen Recording** lets localdive capture the screen.
2. **System Settings > Privacy & Security > Accessibility** lets localdive control the pointer, keyboard and global hotkeys.
3. **System Settings > Privacy & Security > Microphone** lets localdive record spoken requests. You can skip this permission for text-only use.

Quit and reopen the host app after changing a permission. Run `localdive doctor` to check Screen Recording and Accessibility, and `localdive doctor --voice` to check microphone devices.

## Windows permissions and elevated apps

Use a standard PowerShell window for ordinary work. Windows blocks input to an elevated app from a process with standard permissions. If the target app runs as administrator, start localdive from an elevated PowerShell window too.

`localdive doctor` reports `Running elevated` or `Standard process permissions` under `Windows input`. Run localdive elevated only when the target requires it.

## Linux display sessions

X11 is fully supported. Make sure `DISPLAY` is set and run localdive inside the graphical session.

Wayland has input and capture limits in this release. Use an X11 session or XWayland. When `WAYLAND_DISPLAY` is set, `localdive doctor` reports `Wayland with X11 input limits` and suggests an X11 session or XWayland. Native portal and ydotool backends are planned in [ROADMAP.md](../ROADMAP.md).

On a headless machine, the doctor reports `No display detected`. Install and configure a desktop session before using screen or input tools.

## Next steps

- Try `localdive do "Open https://github.com/EschatiaLabs/localdive in my browser"`.
- Read [models](models.md) to select hardware-appropriate tags.
- Review [safety](safety.md) before allowing autonomous actions.
- Use [troubleshooting](troubleshooting.md) when the doctor reports `FIX`.
