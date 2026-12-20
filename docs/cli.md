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

`--listen` and the voice flags override the current configuration for that process. `--no-voice` without `--listen` needs no speech models. The default listen mode is `always`. Reply voice starts automatically only when the voice extra and cached TTS model are available.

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

Add `--verbose` to see every decision with its other choices, how a control was found, and the seconds per model call:

```sh
localdive do "Click the Back button" --verbose
```

Point at one target:

```sh
localdive point "the Send button"
```

### When something fails

A failed command prints what happened, why, and what you can do. The exit code tells a script the same:

| Code | Meaning |
|---|---|
| `0` | Done |
| `1` | Another error. The text names it |
| `2` | The command line is wrong |
| `3` | The target was not found on the screen |
| `4` | localdive acted and could not confirm the result |
| `5` | A question needs your answer and nobody could be asked |
| `6` | You said no |
| `7` | A model or the model server did not answer |
| `8` | The step limit or the time limit (`max_seconds`) was reached |
| `130` | You stopped it |

localdive keeps the last run, whatever started it: the command line, the bar, an MCP client or Hermes. Print it for a bug report:

```sh
localdive logs
```

Text that localdive typed is left out. Your request and the names on the screen are in it, so read it before you share it.

## Setup and diagnostics

| Command | What it does |
|---|---|
| `localdive setup` | Names the profile for this computer and the missing models. Changes nothing |
| `localdive setup --yes` | Downloads the missing models, saves the profile and runs the doctor |
| `localdive models list` | Lists the profiles and the models on your servers |
| `localdive models pull balanced` | Downloads, selects and checks one profile |
| `localdive models pull voice` | Downloads the speech models |
| `localdive doctor` | Uses every part once and says what works |
| `localdive doctor --quick` | The same without asking the models |
| `localdive doctor --models-only` | Checks the configured models without interacting with the desktop |
| `localdive doctor --voice` | Checks the speech models and the microphone too |
| `localdive config show` | Prints the settings in use |

`setup --yes`, `models pull` and `doctor` end with exit code `1` when something needs a fix. See [troubleshooting](troubleshooting.md) for every line of the doctor.

## MCP server

```sh
localdive mcp
```

The default transport is stdio. The optional HTTP transport accepts a loopback address only. See [MCP](mcp.md) for client examples and risky-action behavior.
