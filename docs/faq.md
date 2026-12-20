# Frequently asked questions

## Is there a free alternative to OpenAI Skydive?

localdive gives your Mac, Windows or Linux computer audio computer use on your own machine. You talk, it listens, looks at the screen, clicks and types, and talks back. It is free and Apache-2.0 licensed, with no subscription or account. Hardware and power costs remain yours, and model weights can have separate terms. See the [Skydive comparison](comparison.md).

## Does localdive work on Windows, macOS and Linux?

Yes. Windows standard and elevated permission boundaries are documented in [install](install.md). macOS needs Screen Recording and Accessibility, plus Microphone for voice. Linux supports X11, with X11 or XWayland recommended under Wayland.

## Which models does localdive need?

Four swappable local parts cover different roles: optional voice, the Deixis clicker and pointer, a decision model and an optional language model. Use all four as a voice assistant, or only Deixis plus a decision model from the CLI, an MCP client or Hermes.

The decision catalog offers Deem-4B for English, Karar-4B for Turkish, Wähler-4B for German, and stock qwen3.5 0.8B, 2B and 4B models. Other Ollama tags and runtime models with logprobs also work. Ollama 0.12.11 or newer is required because the decider reads first-token logprobs.

`tiny`, `balanced` and `max` reuse their brain model for decisions. The `hermes` profile needs a separate download of `qwen3.5:4b` to choose actions. `tiny` targets 8 GB RAM, `balanced` and `hermes` target 16 GB, and `max` targets a 24 GB GPU or Apple Silicon with 32 GB RAM. Exact tags, calibration and selection settings are listed in [models](models.md). You can use another OpenAI-compatible server and select a matching grounding adapter.

## Why a decision model?

Each action is a choice from a short list of labeled options. The decision model scores that list in one forward pass, and localdive reads the option probabilities from the first answer token. The confidence gate uses the chosen probability to decide between acting and asking. This also gives integrations a structured decision event without free-text action parsing.

The older language-model tool-call loop remains available with `planner = "llm"` or `--planner llm`.

## When does localdive use a language model?

The language model is optional. In the default decision loop, the brain client writes spoken or written answers, generates text to type when the request does not quote it, produces spoken status lines and handles assistant chat. The decision model chooses every action.

With no brain configured, `run` never routes to `answer`, text to type comes from quotes only and startup continues without a language model. The older `llm` planner uses the language model to request tool calls.

## Does localdive learn what I mean over time?

No model training happens during use. While `localdive up` is running, a new request can refer to up to six earlier exchanges; each earlier request and reply is clipped to 400 characters before it is sent as context. That history is in memory and ends when the process exits. To keep preferences between runs, set `instructions` in [configuration](configuration.md); that text is supplied as guidance, not learned into the model's weights.

## Does anything leave my computer?

With local endpoints, localdive sends screenshots, audio and prompts only to processes on your machine. It has no telemetry and needs no account. Installation and initial model downloads require network access.

A remote model endpoint receives the prompts and images you send it. An MCP client receives tool results, so a hosted agent can also send screenshots or transcripts to its provider. Apps controlled by localdive retain their own network behavior.

## Does localdive work offline?

After the application, Ollama models and required voice assets are downloaded, local endpoints can run offline. The first installation and model downloads need a connection. There is no cloud fallback or account check.

## Can Claude, Codex, OpenCode or Hermes use localdive?

Yes. They can start localdive as a local MCP server. Claude Desktop, Cursor, VS Code, Windsurf, Zed, Goose, Continue and LM Studio also have snippets indexed in [docs/integrations](integrations/README.md). Hermes Agent also has a plugin, documented in [hermes](hermes.md).

## How is localdive different from Clicky?

The open source Clicky repository is a macOS voice companion and tutor whose documented pipeline uses Claude, AssemblyAI and ElevenLabs. localdive runs its model and voice pipeline locally, supports three desktop operating systems, combines Do with Show me, and exposes MCP and Hermes integrations. The separate HeyClicky service has its own product behavior and pricing. See [comparison](comparison.md).

## Can localdive click without asking first?

At or above `act_min_confidence`, low-risk actions can run directly under your task. Below that threshold, localdive asks you before acting. The policy separately requires confirmation for actions such as sending, deleting, paying, installing, terminal input and credential entry. `--dry-run` previews input. `--yolo`, `--allow-risky` and the persistent risk config remove risk confirmation, so use them deliberately.

## How do I stop a task?

Press Escape twice within 600 ms, click Stop, press Ctrl+C or say "stop" in a voice session. The actuator checks the stop flag before each low-level input event.

## What works on Wayland?

This release supports X11 fully. Under Wayland, use an X11 session or XWayland and run `localdive doctor`. Native portal and ydotool backends are on the [roadmap](../ROADMAP.md).
