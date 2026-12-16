# Install localdive

localdive supports Windows, macOS and Linux. Python 3.11 or newer is required. The default profiles also need [Ollama](https://ollama.com) running on the same machine.

## Install

### Any OS with npm

The easiest start on any OS. It needs Node.js 18 or newer and either uv or pipx on `PATH`.

```sh
npx localdive
npm install -g localdive
```

`npx localdive` and `npm install -g localdive` need the localdive npm release. Until it is published, use the Homebrew, Scoop, uv, or pipx commands below.

### macOS and Linux

```sh
brew install eschatialabs/tap/localdive
```

### Windows

```powershell
scoop bucket add eschatialabs https://github.com/EschatiaLabs/scoop-bucket
scoop install localdive
```

### Any OS with uv

```sh
uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

### Any OS with pipx

```sh
pipx install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"
```

The npm launcher runs the pinned GitHub release wheel with the `all` extra.

The `all` extra includes the PySide6 overlay, sherpa-onnx voice support, sounddevice and the platform frameworks. The base package includes the CLI, MCP server, local runtime clients, screen capture, actions and agent loop.

## Uninstall

If you installed localdive with uv, remove the tool with:

```sh
uv tool uninstall localdive
```

Uninstalling the tool may leave your local files behind. If you want to remove them too, check the user config directory for `config.toml`, the user data directory for `actions.jsonl` (the default action log), and the platformdirs cache under `localdive/models` for downloaded voice models. Run `localdive config path` **before uninstalling** to find the exact config location on your system. See [Local files](architecture.md#local-files) for what each directory contains. Delete only the files you no longer need.

## Set up models

Start Ollama before using a default profile. Review the profile and exact `ollama pull` commands that localdive recommends:

```sh
localdive setup
```

`setup` downloads only the brain and eyes models from Ollama. The default decider reuses the brain model, so the decision loop needs no extra download. Voice assets download through the sherpa-onnx registry when the voice code first needs them. You can also choose a profile yourself:

```sh
localdive models list
localdive models pull balanced
```

Start localdive once. It stays running in the background and keeps listening. Mute it any time. Enable start at login if you want it ready after a restart:

```sh
localdive up
localdive autostart enable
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
