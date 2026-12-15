# Do and Show me

localdive has two agent modes. Choose Do for automation and Show me for guidance.

## Do mode

Do mode captures the screen, asks the brain for the next tool call, grounds targets with the eyes, applies the safety policy and performs the action. It repeats until the model finishes or fails, the step limit is reached, the stop event fires, or three failures occur in a row.

```sh
localdive do "Open https://github.com/EschatiaLabs/localdive in my browser"
```

The agent registry exposes these actions in Do mode:

| Tool | Purpose |
|---|---|
| `click` | Left, right or middle click, with an optional double click |
| `type_text` | Type into the focused field or a target, optionally pressing Enter |
| `press_keys` | Press a key combination |
| `scroll` | Scroll up, down, left or right |
| `drag` | Drag one described element to another |
| `open` | Open an app, HTTP(S) URL, mailto URL or local path |
| `point` | Draw a pointer without clicking |
| `wait` | Wait before the next screenshot |
| `say` | Speak a short message |
| `ask_user` | Ask a yes or no question |
| `done` | Finish with a summary |
| `fail` | Stop with a reason |

The default limit is 25 steps. Change `max_steps` in the [configuration](configuration.md).

## Show me mode

Show me removes every input action from the model's registry. It can point, speak, wait, ask a question, finish or fail. It cannot click, type, scroll, drag or open apps.

```sh
localdive do "Show me where to change the wallpaper" --show
```

The pointer layer draws a ring or highlight box and a short note. Voice output can explain the next step. You stay in control of the mouse and keyboard.

## Point once

Use the direct command when you need one visual pointer:

```sh
localdive point "the Save button"
localdive point "the Export menu" --profile balanced
```

The overlay must be running and able to draw on the target monitor.

## Preview and override flags

| Flag | Commands | Effect |
|---|---|---|
| `--show` | `do` | Use Show me mode |
| `--dry-run` | `do`, `point` | Plan and draw actions without sending input |
| `--yolo` | `do`, `point` | Skip risky-action confirmation for this invocation |
| `--profile NAME` | `do`, `point` | Use `tiny`, `balanced`, `max` or `hermes` instead of the saved configuration |

Examples:

```sh
localdive do "Click the Save button" --dry-run
localdive do "Open the report" --profile tiny
localdive do "Submit the form" --yolo
```

`--yolo` removes a safety boundary. Use it only when you accept every action the agent may take. The MCP server has a separate `--allow-risky` flag described in [safety](safety.md).

## Start the desktop interface

```sh
localdive up
```

The desktop interface combines the overlay, voice input and hotkeys. The pill shows status and transcripts, accepts typed tasks, switches modes and provides a Stop button. The pointer layer is hidden from captures where the OS supports exclusion, or hidden for the capture frame on Linux.

## Stop a task

Press Escape twice within 600 ms, use the Stop button, press Ctrl+C or say "stop" during a voice session. The actuator checks the stop flag before every low-level input event.
