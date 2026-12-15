# Contributing to localdive

localdive is small enough that a careful patch gets reviewed quickly. Here is the short version.

## Fast path

1. Fork the repository and clone your fork.
2. Install uv if you do not have it. macOS and Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`. Windows: `powershell -c "irm https://astral.sh/uv/install.ps1 | iex"`.
3. `uv sync --all-extras`
4. `uv run pytest`
5. Run the app on your OS: `uv run localdive doctor`, then `uv run localdive up`.

If a step fails on your machine, open a bug report with the `localdive doctor` output. That is useful on its own.

## Before you start

- For anything larger than a typo, open an issue or a Discussion first. It saves a rewrite.
- Good first issues are scoped for one sitting and list the files and the acceptance check.
- Keep pull requests small. One behavior per PR.

## What a good change looks like

- Type hints on public functions. Ruff clean with `uv run ruff check .`.
- A test for every module you touch. Unit tests use fakes, and no model runs in CI.
- Cross-platform by default. Guard OS-specific imports and never assume a path separator or a shell.
- Short comments that explain why. The code should explain what.
- No telemetry, no account, and no new network call without a config flag and a note in the PR.

## Adding things

### A model adapter

Grounding formats live in `src/localdive/grounding/`. An adapter reads the model's output, extracts coordinates, and maps them back through the shot's origin, scale and downscale factor. Add a parser module, register it in the adapter map, and add recorded outputs under `tests/`, including NOT_FOUND and malformed text. Read the model card for the exact prompt and coordinate convention. Do not guess.

### A runtime

Providers live in `src/localdive/providers/`. `openai_compat.py` talks to any `/v1/chat/completions` endpoint, and `detect.py` probes the local ports we know. A new runtime needs a probe, a model list call, and a profile entry in `src/localdive/models.toml`. Verify every model tag against the vendor's page before you add it.

### A voice backend

The voice code lives in `src/localdive/voice/` behind the `STT` and `TTS` protocols in `interfaces.py`. Keep audio I/O behind `sounddevice`, return plain text from STT, and make `speak` block until done or stopped. Tests use fake audio arrays.

### An MCP tool

The tool registry is `src/localdive/agent/tools.py`, shared by the agent, the MCP server and the Hermes plugin. Add the JSON schema there, expose it in `mcp_server.py`, and route risky actions through `safety/policy.py`. Update the tool list in the docs. Tests call the tool with a recording actuator.

### A platform backend

`Screen` and `Actuator` live in `interfaces.py`. Windows and macOS code may import platform frameworks; Linux X11 is the reference path. Guard imports with `sys.platform`, keep the module importable on other systems, and say in the PR what you tested on real hardware. Wayland input is a roadmap item and the current limits are documented.

## Commit style

Conventional Commits with a scope:

```
feat(grounding): add uitars adapter
fix(actions): clamp scroll amount
docs(install): explain the macOS permissions
```

Imperative subject, lowercase after the colon, no trailing period. Use the body for the reason.

## Where to ask

- Questions and setup help: GitHub Discussions, Q&A category.
- Bugs: the bug report form.
- Security: private vulnerability reporting. See [SECURITY.md](SECURITY.md).

## License

localdive is Apache-2.0. By contributing you agree your work ships under the same license.
