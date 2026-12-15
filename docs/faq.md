# Frequently asked questions

## Is there a free alternative to OpenAI Skydive?

localdive is free and Apache-2.0 licensed. It runs models on your hardware and needs no subscription or account. Hardware and power costs remain yours, and model weights can have separate terms. See the [Skydive comparison](comparison.md).

## Does localdive work on Windows, macOS and Linux?

Yes. Windows standard and elevated permission boundaries are documented in [install](install.md). macOS needs Screen Recording and Accessibility, plus Microphone for voice. Linux supports X11, with X11 or XWayland recommended under Wayland.

## Which models does localdive need?

The shipped profiles use a Qwen or Hermes brain model as the default decider and language client, with Deixis eyes through Ollama. The default decider reuses the brain model, so it needs no extra download. `tiny` targets 8 GB RAM, `balanced` and `hermes` target 16 GB, and `max` targets a 24 GB GPU or Apple Silicon with 32 GB RAM. Exact tags are listed in [models](models.md).

You can use another OpenAI-compatible server and select a matching grounding adapter. The decider endpoint must return first-token logprobs. Ollama 0.12.11 or newer is required for the shipped Ollama setup.

## Why a decision model?

Each action is a choice from a short list of labeled options. The decision model scores that list in one forward pass, and localdive reads the option probabilities from the first answer token. The confidence gate uses the chosen probability to decide between acting and asking. This also gives integrations a structured decision event without free-text action parsing.

The older language-model tool-call loop remains available with `planner = "llm"` or `--planner llm`.

## When does localdive use a language model?

In the default decision loop, the existing brain client writes answers, generates text to type when the request does not quote it and produces spoken status lines. The decision model chooses every action. The older `llm` planner also uses the language model to request tool calls.

## Does anything leave my computer?

With local endpoints, localdive sends screenshots, audio and prompts only to processes on your machine. It has no telemetry and needs no account. Installation and initial model downloads require network access.

A remote model endpoint receives the prompts and images you send it. An MCP client receives tool results, so a hosted agent can also send screenshots or transcripts to its provider. Apps controlled by localdive retain their own network behavior.

## Does localdive work offline?

After the application, Ollama models and required voice assets are downloaded, local endpoints can run offline. The first installation and model downloads need a connection. There is no cloud fallback or account check.

## Can Claude, Codex, OpenCode or Hermes use localdive?

Yes. They can start localdive as a local MCP server. Claude Desktop, Cursor, VS Code, Windsurf, Zed, Goose, Continue and LM Studio also have snippets indexed in [docs/integrations](integrations/README.md). Hermes Agent has an additional native plugin documented in [hermes](hermes.md).

## How is localdive different from Clicky?

The open source Clicky repository is a macOS voice companion and tutor whose documented pipeline uses Claude, AssemblyAI and ElevenLabs. localdive runs its model and voice pipeline locally, supports three desktop operating systems, combines Do with Show me, and exposes MCP and Hermes integrations. The separate HeyClicky service has its own product behavior and pricing. See [comparison](comparison.md).

## Can localdive click without asking first?

Low-risk actions can run directly under your task. The policy requires confirmation for actions such as sending, deleting, paying, installing, terminal input and credential entry. `--dry-run` previews input. `--yolo`, `--allow-risky` and the persistent risk config remove confirmation, so use them deliberately.

## How do I stop a task?

Press Escape twice within 600 ms, click Stop, press Ctrl+C or say "stop" in a voice session. The actuator checks the stop flag before each low-level input event.

## What works on Wayland?

This release supports X11 fully. Under Wayland, use an X11 session or XWayland and run `localdive doctor`. Native portal and ydotool backends are on the [roadmap](../ROADMAP.md).
