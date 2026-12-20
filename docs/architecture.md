# Architecture

localdive separates screen capture, accessibility snapshots, action decisions, visual grounding, language generation, policy and input. The Python API connects those parts to the CLI and the MCP server.

```mermaid
flowchart LR
    User[User] --> CLI[Typer CLI]
    User --> Desktop[Overlay and hotkeys]
    OtherAgent[MCP client] --> MCP[MCP server]
    Hermes[Hermes Agent plugin] --> MCP
    CLI --> API[Python API]
    Desktop --> API
    MCP --> API
    API --> Runtime[Shared runtime]
    Runtime --> Screen[Screen capture]
    Runtime --> A11y[OS accessibility tree]
    Runtime --> Agent[Agent loop]
    Runtime --> Voice[Voice session]
    Voice --> Bus[Event bus]
    Bus --> Agent
    Bus --> Desktop
    Screen --> Agent
    A11y --> Agent
    Agent --> Options[Labeled action options]
    Options --> Decider[One decision forward pass]
    Decider --> Gate{Confidence gate}
    Gate -->|At or above threshold| Policy[Safety policy]
    Gate -->|Below threshold| Ask[Ask the user]
    Ask --> Desktop
    Policy --> Actuator[Native actuator]
    Actuator --> Change[Check for a screen change]
    Change --> Agent
    Agent --> Brain[Language model for replies and text]
    Agent --> Grounder[Deixis grounding fallback]
    Decider --> Endpoint[Configured model endpoints]
    Brain --> Endpoint
    Grounder --> Endpoint
    Agent --> Log[JSONL action log]
```

## Source map

| Path | Responsibility |
|---|---|
| `src/localdive/api.py` | Shared Python facade for the CLI and the MCP server |
| `src/localdive/agent/` | Decision-loop orchestration and the older language-model planner |
| `src/localdive/decide/` | Labeled option decisions, first-token probabilities and calibration |
| `src/localdive/a11y/` | UI Automation, AX and AT-SPI element snapshots |
| `src/localdive/perception/` | Monitor capture and display metadata |
| `src/localdive/grounding/` | Model-specific target parsing and coordinate mapping |
| `src/localdive/providers/` | Decision requests with logprobs, language and grounding requests, runtime discovery and Ollama model management |
| `src/localdive/actions/` | Native application, pointer and keyboard input |
| `src/localdive/safety/` | Risk policy, confirmation decisions and stop state |
| `src/localdive/overlay/` | Qt bar (`Pill`), pointer layers and confirmation dialog |
| `src/localdive/voice/` | Audio, push-to-talk, speech recognition and speech output |
| `src/localdive/interfaces.py` | Shared data classes and protocols |
| `src/localdive/events.py` | Thread-safe event subscriptions and delivery |
| `integrations/` | MCP client examples and the Hermes plugin |

## Request path

1. The CLI, overlay or MCP server calls the Python API with a goal. The runtime creates the screen, accessibility source, decider, language client, grounder, actuator and policy from the effective configuration.
2. The agent captures a monitor and takes an accessibility snapshot of the active window. The snapshot contains element names, roles, values and boxes from UI Automation, AX or AT-SPI. Screenshots are downscaled to `max_side`, whose default longest side is 1280 pixels.
3. The goal, short history, active window and current elements become a short list of labeled options.
4. The decision model scores the options in one forward pass. localdive reads the probabilities from the first answer token's logprobs and selects an option. A fitted temperature is applied when calibration is configured.
5. The confidence gate compares the chosen option's probability with `act_min_confidence`. At or above the threshold, the action continues to the safety policy. Below it, localdive asks the user and waits.
6. For a described target, localdive uses the center of its accessible element box. Deixis supplies coordinates from the screenshot when the accessibility tree has nothing usable. The grounding adapter maps those coordinates through downscaling, monitor origin and display scale.
7. The language client runs only when the chosen action needs words: an answer, text to type that was not quoted in the request, or a spoken status line. The safety policy then evaluates the action and its text against the active window. A risky action needs confirmation or an explicit override.
8. The actuator performs the input and the event bus emits progress. localdive checks whether the screen changed, then captures the next state.

The loop stops on `done`, `fail`, the configured step limit, a stop event or three consecutive failures. Show mode limits decisions to pointing, speech, waiting, questions and completion. [Do and Show me](modes.md) lists the available actions and the request router.

The older capture-and-tool-call loop remains available with `planner = "llm"` or `localdive do --planner llm`. In that loop, the language model returns a native tool call or a strict JSON action at each step. The default is `planner = "decision"`.

## Runtime roles

- **Decider:** scores labeled options in one forward pass and reads first-token logprobs.
- **Accessibility source:** reads named elements, roles, values and boxes through UI Automation, AX or AT-SPI.
- **Confidence gate:** acts at or above `act_min_confidence` and asks below it.
- **Brain:** the existing OpenAI-compatible client, used for replies, generated text to type and spoken status lines. The older `llm` planner also uses it for tool calls.
- **Eyes:** Deixis with its grounding adapter when accessibility has no usable target. Holo, UI-TARS and generic JSON adapters remain available for custom grounding setups.
- **Screen:** monitor capture with physical pixels, origin and scale metadata.
- **Actuator:** native pointer and keyboard input with a stop check before each low-level event.
- **Policy:** deterministic risk evaluation outside the model.
- **Event bus:** thread-safe status, transcript, step, decision, action, point, confirmation, speech, completion, error and stop events. A decision event carries the question, option probabilities, choice, confidence and calibration state.

## Screen and coordinate contracts

`Shot` contains a PIL image in physical pixels, a monitor index, the monitor's top-left origin in global physical pixels, and the display scale. The scale converts between physical pixels and operating-system input units.

`Point` contains global input coordinates, a `found` flag, an optional bounding box and an optional note. Actuators consume these global coordinates directly.

Each grounding adapter parses its model's output, including missing-target and malformed responses. It then reverses image downscaling, adds the monitor origin and applies the display scale. This keeps model-specific formats out of the agent loop and actuators. Accessibility element boxes use the same global input coordinates as the actuators. The shared `Screen`, `Grounder`, `Brain`, `Actuator`, `STT`, `TTS` and `Overlay` protocols live in `src/localdive/interfaces.py`. Decision and accessibility protocols live in `src/localdive/decide/types.py` and `src/localdive/a11y/types.py`.

For example, take a Retina shot of 2000 by 1000 physical pixels on a monitor whose origin is `(3840, 0)`, with a display scale of `2.0`. The image is downscaled by half before the model sees it, so the model answers in the 1000 by 500 image it saw: say `(250, 100)`. Model coordinates are always relative to that downscaled image, never to the full shot or the global desktop. The adapter first undoes the downscale, then adds the origin, then divides by the scale:

```text
x: round((3840 + 250 * 2000 / 1000) / 2.0) = round(4340 / 2.0) = 2170
y: round((0 + 100 * 1000 / 500) / 2.0) = round(200 / 2.0) = 100
```

The actuator therefore receives the global input point `(2170, 100)`. [`tests/test_grounding.py`](../tests/test_grounding.py) is the reference implementation of this mapping, including the normalized-coordinate adapters that first rescale their 0-to-1000 answers into the downscaled image size.

## Providers and model profiles

Provider discovery checks loopback services for Ollama, LM Studio, llama.cpp, vLLM and mlx-vlm. The decision runtime needs first-token logprobs and requires Ollama 0.12.11 or newer with the shipped Ollama configuration. The OpenAI-compatible provider handles language generation, image data and the older planner's tool schemas. Ollama model downloads happen only through the explicit model-pull command.

`src/localdive/models.toml` defines the `tiny`, `balanced`, `max` and `hermes` profiles. Each profile selects a brain, eyes and grounding adapter, plus speech recognition and speech output. `tiny`, `balanced` and `max` reuse their brain model for decisions. The `hermes` profile needs a separate download of `qwen3.5:4b` to choose actions. Deem-4B is the trained option with built-in calibration. [Models](models.md) explains the hardware targets, calibration and selection commands.

## Voice

The voice package keeps audio input at 16 kHz mono. Push-to-talk moves between idle, listening and transcribing states. sherpa-onnx provides STT, VAD and TTS. The speech worker receives `say` events, and stop events cut playback and the active take.

The voice model registry handles downloads, cache paths, required data files and SHA-256 checks. Downloads require confirmation or the explicit yes flag. Audio and transcription stay on the machine with the supplied local engines.

## Overlay and threading

Qt runs on the main thread. Agent, audio and hotkey work runs on worker threads, with the event bus and Qt signals connecting them. The bar exposes status, transcript, mode selection, text input and Stop. A pointer layer per monitor draws rings, boxes, callouts and the ghost cursor, which glides to the target before an action lands there.

Windows uses display affinity to exclude overlay windows from captures. macOS uses window sharing settings through pyobjc. Linux hides the layer for the capture frame. The confirmation dialog accepts Enter or yes, denies Escape or no, and denies on timeout.

## Safety and stopping

Screen text is untrusted input. The system prompt carries that rule, and the deterministic policy enforces it independently of model output. Sending, submitting, posting, deleting, purchases, payments, transfers, installation, terminal input, closing unsaved work, and credentials or payment details require confirmation unless the user selects an explicit override.

Dry-run mode draws proposed actions without sending input. Escape twice, the Stop button, Ctrl+C and the stop event all set the same stop state. The actuator checks that state before every low-level input event. See [Safety](safety.md) for the user-facing controls.

## Integration boundary

The MCP server calls the same API as the CLI. Risk checks are shared across those entry points. MCP adds client elicitation when no overlay is available and refuses risky actions when the client cannot confirm them, unless the server has an explicit risky-action override. The Hermes plugin starts the MCP server. [MCP](mcp.md) documents the exposed tools and transports.

## Platform constraints

Windows enables per-monitor DPI awareness at startup. Interacting with an elevated application requires an elevated localdive process.

macOS needs Screen Recording, Accessibility and Microphone permissions for the application that starts localdive. The doctor names that application and the settings pane.

Linux supports X11. Wayland capture and global input have session-dependent limits, so the doctor command explains the X11 or XWayland options.

## Local files

The user config directory holds `config.toml`. The user data directory holds `actions.jsonl` by default, and `last-run.log` for `localdive logs`. The platformdirs cache holds downloaded voice models below `localdive/models`. Run `localdive config path` for the exact config location on your system.

## Tests

Unit tests use fake screens, accessibility sources, scripted deciders and brains, recorded grounding responses and recording actuators. They cover decisions, calibration and model output parsing without loading a model. Overlay tests use Qt's offscreen platform, and voice tests replace audio devices and speech engines with fakes.

The X11 integration test under `tests/integration/` creates a small desktop window, uses a scripted grounder and sends real pointer input under Xvfb. CI runs lint, unit tests across Windows, macOS and Linux, the X11 integration test, and package builds.
