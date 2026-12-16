# Command line

Run `localdive --help` for the installed command set. Append `--help` to a command for its options.

## Desktop session

```sh
localdive up
```

`localdive` with no command also starts the desktop session.

| Option | Meaning |
|---|---|
| `--headless` | Skip Qt and write duplex events as JSON lines |
| `--listen always` | Keep the microphone open and segment speech with VAD |
| `--listen push_to_talk` | Transcribe only while the configured talk key is held |
| `--listen off` | Disable microphone input |
| `--voice` | Speak reply text when the voice runtime is available |
| `--no-voice` | Keep reply text and disable speech output and microphone input (unless `--listen` is given) |

`--listen` and the voice flags override the current configuration for that process. The default listen mode is `always`. Reply voice starts automatically only when the voice extra and cached TTS model are available.

Headless example:

```sh
localdive up --headless --listen always --no-voice
```

Each output line is a JSON object with `type`, `data` and monotonic `ts` fields. See the [duplex event contract](duplex.md#event-contract).

Only one desktop or headless session runs for the current user. Running `localdive up` again brings the existing desktop bar forward and exits. Stop the running session with:

```sh
localdive stop
```

## Start at login

```sh
localdive autostart enable
localdive autostart status
localdive autostart disable
```

The login item runs `localdive up` for the current user. localdive writes a LaunchAgent under `~/Library/LaunchAgents` on macOS, an HKCU Run value on Windows, or an XDG desktop entry under `~/.config/autostart` on Linux. These commands do not require administrator privileges.

## One request

Route one request through the decision model:

```sh
localdive run "What is open?"
```

Run a desktop task directly:

```sh
localdive do "Open the calculator"
```

Add `--show` to point and explain without sending mouse or keyboard input. Add `--dry-run` to preview an action plan. Risky actions still require confirmation unless `--yolo` is supplied.

Point at one target:

```sh
localdive point "the Send button"
```

## Setup and diagnostics

```sh
localdive setup
localdive doctor --voice
localdive models list
localdive config show
```

`setup` reports local runtimes and recommends a profile. `doctor --voice` checks the optional voice packages and audio devices. Model downloads require an explicit setup or approval step.

## MCP server

```sh
localdive mcp
```

The default transport is stdio. The optional HTTP transport accepts a loopback address only. See [MCP](mcp.md) for client examples and risky-action behavior.
