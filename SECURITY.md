# Security

localdive controls the mouse, keyboard, screen and microphone, so security reports matter here.

## Supported versions

0.1.x receives security fixes. Older pre-release builds do not.

## Reporting

Use GitHub private vulnerability reporting: open the Security tab and choose "Report a vulnerability". Do not open a public issue for a vulnerability.

Include:

- localdive version from `localdive version`
- OS and display server
- model profile and runtime
- `localdive doctor` output
- reproduction steps and the impact you see

Remove private screen content and paths before you send logs.

## Scope

- Input injection: text or keys from an untrusted source reaching the actuator.
- Permission misuse: an action that runs without the confirmation the policy promises.
- Prompt injection: on-screen text or a web page that makes the agent take a risky action.
- Supply chain: dependencies, model downloads, checksums, and installation paths.
- Unsafe defaults in config, model profiles or the MCP server.

Out of scope: model answer quality, missing features, and behavior in `--yolo` or `--dry-run` that matches the documented design.

## How the safety model works

- On-screen text is treated as untrusted data.
- Risky actions need confirmation unless `--yolo`. That covers send, submit, post, delete, pay, buy, transfer, install, typing into a terminal, closing unsaved work, and anything with a password or card number.
- `--dry-run` draws what it would do and acts on nothing.
- Stop with Escape twice, the Stop button, Ctrl+C, or the `stop` event. The actuator checks the stop flag before every low-level input event.
- Actions are logged as JSONL in the data dir.

## What to expect

Every report gets a reply on the advisory. Fixes and credit are coordinated there. Build machines never run models, so a reproduction may need your logs.
