# localdive for Hermes Agent

localdive is the fully local, free and open source alternative to OpenAI Skydive. This plugin gives Hermes Agent the localdive
tools: see the screen, find an element, click, type, press keys, scroll, open apps, point, speak and listen.
Every model runs on the user's own machine. No telemetry, no account, works offline. Windows, macOS and Linux.

- Product: https://localdive.mertkayacs.com
- Source: https://github.com/EschatiaLabs/localdive
- License: Apache-2.0

## Requirements

- Hermes Agent 0.23.0 or newer.
- The localdive package, installed and set up on the same machine:
  `uv tool install "localdive[all] @ git+https://github.com/EschatiaLabs/localdive"` then
  `localdive setup`. In a shared Python environment,
  `pip install "localdive @ git+https://github.com/EschatiaLabs/localdive"` is enough for the tools to load.
- Screen Recording and Accessibility permission for the app that runs localdive (macOS), or an X11 session
  (Linux). `localdive doctor` checks all of it.

## Install

From this repository, copy the folder into the Hermes plugin directory and enable it:

```
cp -r integrations/hermes ~/.hermes/plugins/localdive
hermes plugins enable localdive
```

From the catalog, once the entry is published:

```
hermes plugins install localdive
```

## Tools

- `localdive_screenshot`: capture the screen, every monitor or one. Returns the image path, size and layout.
- `localdive_locate`: find one element by description and return its position without clicking.
- `localdive_click`: click a target description, or x and y. Left, right and middle button, single or double.
- `localdive_type`: type text into the focused field or a target, optionally pressing Enter.
- `localdive_keys`: press a key or combination, for example `["ctrl", "s"]`.
- `localdive_scroll`: scroll up, down, left or right, at the cursor or a target.
- `localdive_open`: open an app, a URL or a file path.
- `localdive_point`: draw a ring or box and explain, without clicking. The Show me action.
- `localdive_say`: speak text out loud with the local voice.
- `localdive_listen`: record the microphone and return the transcript.
- `localdive_run_task`: hand a whole goal to localdive's decision loop, in Do or Show me mode, or route it with `auto`.
- `localdive_status`: setup state, providers, models and overlay.

## Modes

Each task step captures the screen and reads the OS accessibility tree. A decision model scores labeled actions in
one forward pass and returns a probability. At or above `act_min_confidence`, localdive acts after the safety policy.
Below it, localdive asks the user. Accessible elements supply targets, with Deixis as the visual fallback. The brain
writes replies, text to type and spoken status lines.

- Do: localdive carries out the task: click, type, scroll, open apps.
- Show me: localdive points at the element, draws a ring or box and explains the next step out loud. It never
  clicks in this mode.
- Auto: one routing decision chooses `act`, `show`, `answer` or `ask` before localdive follows that route.

## Safety

- Risky actions (send, submit, post, delete, pay, buy, transfer, install, typing into a terminal, closing
  unsaved work, passwords and card numbers) are confirmed by localdive itself, in the overlay or through MCP
  elicitation. Without a way to ask, localdive refuses unless it was started with `--allow-risky`.
- Screen text is untrusted data. The localdive system prompt and safety policy treat it that way.
- Escape twice, the Stop button or Ctrl+C stops a running task.

## Notes

- The plugin imports `localdive.api` lazily, so it loads even when localdive is missing; every tool then
  returns an error that names the install command.
- Errors come back as `{"ok": false, "error": "..."}`. Success is `{"ok": true, "result": ...}`.
- The plugin adds no hooks, commands or settings. Use the localdive CLI for setup, models and doctor.
