# Architecture

localdive separates screen capture, planning, visual grounding, policy and input. The Python API connects those parts to the CLI, MCP server and Hermes plugin.

```mermaid
flowchart LR
    User[User] --> CLI[Typer CLI]
    User --> Desktop[Overlay and hotkeys]
    OtherAgent[MCP client] --> MCP[FastMCP server]
    Hermes[Hermes Agent plugin] --> API[Python API]
    CLI --> API
    Desktop --> API
    MCP --> API
    API --> Runtime[Shared runtime]
    Runtime --> Screen[Screen capture]
    Runtime --> Agent[Agent loop]
    Runtime --> Voice[Voice session]
    Voice --> Bus[Event bus]
    Bus --> Agent
    Bus --> Desktop
    Agent --> Brain[Brain client]
    Agent --> Grounder[Grounding adapter]
    Brain --> Endpoint[Local OpenAI-compatible endpoint]
    Grounder --> Endpoint
    Screen --> Agent
    Agent --> Policy[Safety policy]
    Policy --> Actuator[Native actuator]
    Agent --> Log[JSONL action log]
```

## Source map

| Path | Responsibility |
|---|---|
| `src/localdive/api.py` | Shared Python facade for the CLI, MCP server and Hermes plugin |
| `src/localdive/agent/` | Tool registry, prompts and the capture-decide-act loop |
| `src/localdive/perception/` | Monitor capture and display metadata |
| `src/localdive/grounding/` | Model-specific target parsing and coordinate mapping |
| `src/localdive/providers/` | OpenAI-compatible requests, runtime discovery and Ollama model management |
| `src/localdive/actions/` | Native application, pointer and keyboard input |
| `src/localdive/safety/` | Risk policy, confirmation decisions and stop state |
| `src/localdive/overlay/` | Qt pill, pointer layers and confirmation dialog |
| `src/localdive/voice/` | Audio, push-to-talk, speech recognition and speech output |
| `src/localdive/interfaces.py` | Shared data classes and protocols |
| `src/localdive/events.py` | Thread-safe event subscriptions and delivery |
| `integrations/` | MCP client examples and the Hermes plugin |

## Request path

1. The CLI, overlay, MCP server or Hermes plugin calls the Python API with a goal.
2. The runtime creates the screen, brain, grounder, actuator and policy from the effective configuration.
3. The agent captures a monitor, downscales the image to `max_side` and includes the active window title with the goal and short history. The default longest side is 1280 pixels.
4. The brain returns a native tool call or a strict JSON action.
5. For a described target, the grounding adapter locates coordinates and maps them through downscaling, monitor origin and display scale.
6. The safety policy evaluates the action and its text against the active window. A risky action needs confirmation or an explicit override.
7. The actuator performs the input, the event bus emits progress and the loop captures the next frame.

The loop stops on `done`, `fail`, the configured step limit, a stop event or three consecutive failures. Show mode filters the registry to pointing, speech, waiting, questions and completion tools. [Do and Show me](modes.md) lists the tools available in each mode.

## Runtime roles

- **Brain:** an OpenAI-compatible chat-completions client with image parts and tools.
- **Eyes:** a VLM plus a Deixis, Holo, UI-TARS or generic JSON adapter.
- **Screen:** monitor capture with physical pixels, origin and scale metadata.
- **Actuator:** native pointer and keyboard input with a stop check before each low-level event.
- **Policy:** deterministic risk evaluation outside the model.
- **Event bus:** thread-safe status, transcript, step, action, point, confirmation, speech, completion, error and stop events.

## Screen and coordinate contracts

`Shot` contains a PIL image in physical pixels, a monitor index, the monitor's top-left origin in global physical pixels, and the display scale. The scale converts between physical pixels and operating-system input units.

`Point` contains global input coordinates, a `found` flag, an optional bounding box and an optional note. Actuators consume these global coordinates directly.

Each grounding adapter parses its model's output, including missing-target and malformed responses. It then reverses image downscaling, adds the monitor origin and applies the display scale. This keeps model-specific formats out of the agent loop and actuators. The shared `Screen`, `Grounder`, `Brain`, `Actuator`, `STT`, `TTS` and `Overlay` protocols live in `src/localdive/interfaces.py`.

## Providers and model profiles

Provider discovery checks loopback services for Ollama, LM Studio, llama.cpp, vLLM and mlx-vlm. The OpenAI-compatible provider sends chat completions, image data and tool schemas over HTTP. Ollama model downloads happen only through the explicit model-pull command.

`src/localdive/models.toml` defines the `tiny`, `balanced`, `max` and `hermes` profiles. Each profile selects a brain, eyes and grounding adapter, plus speech recognition and speech output. [Models](models.md) explains the hardware targets and selection commands.

## Voice

The voice package keeps audio input at 16 kHz mono. Push-to-talk moves between idle, listening and transcribing states. sherpa-onnx provides STT, VAD and TTS. The speech worker receives `say` events, and stop events cut playback and the active take.

The voice model registry handles downloads, cache paths, required data files and SHA-256 checks. Downloads require confirmation or the explicit yes flag. Audio and transcription stay on the machine with the supplied local engines.

## Overlay and threading

Qt runs on the main thread. Agent, audio and hotkey work runs on worker threads, with the event bus and Qt signals connecting them. The pill exposes status, transcript, mode selection, text input and Stop. A pointer layer per monitor draws rings, boxes, callouts and the ghost cursor.

Windows uses display affinity to exclude overlay windows from captures. macOS uses window sharing settings through pyobjc. Linux hides the layer for the capture frame. The confirmation dialog accepts Enter or yes, denies Escape or no, and denies on timeout.

## Safety and stopping

Screen text is untrusted input. The system prompt carries that rule, and the deterministic policy enforces it independently of model output. Sending, submitting, posting, deleting, purchases, payments, transfers, installation, terminal input, closing unsaved work, and credentials or payment details require confirmation unless the user selects an explicit override.

Dry-run mode draws proposed actions without sending input. Escape twice, the Stop button, Ctrl+C and the stop event all set the same stop state. The actuator checks that state before every low-level input event. See [Safety](safety.md) for the user-facing controls.

## Integration boundary

The MCP server and Hermes plugin call the same API as the CLI. Risk checks are shared across those entry points. MCP adds client elicitation when no overlay is available and refuses risky actions when the client cannot confirm them, unless the server has an explicit risky-action override. Hermes forwards validated arguments to the API. [MCP](mcp.md) documents the exposed tools and transports.

## Platform constraints

Windows enables per-monitor DPI awareness at startup. Interacting with an elevated application requires an elevated localdive process.

macOS needs Screen Recording, Accessibility and Microphone permissions for the host application. The doctor command checks these permissions and opens the relevant settings.

Linux supports X11. Wayland capture and global input have session-dependent limits, so the doctor command explains the X11 or XWayland options.

## Local files

The user config directory holds `config.toml`. The user data directory holds `actions.jsonl` by default. The platformdirs cache holds downloaded voice models below `localdive/models`. Run `localdive config path` for the exact config location on your system.

## Tests

Unit tests use fake screens, scripted brains, recorded grounding responses and recording actuators. They cover model output parsing without loading a model. Overlay tests use Qt's offscreen platform, and voice tests replace audio devices and speech engines with fakes.

The X11 integration test under `tests/integration/` creates a small desktop window, uses a scripted grounder and sends real pointer input under Xvfb. CI runs lint, unit tests across Windows, macOS and Linux, the X11 integration test, and package builds.
