# Safety

localdive can control your mouse, keyboard, screen and microphone. Start with Show me or `--dry-run`, then move to short Do tasks after you have checked the model and permissions on your machine.

## Five rules to remember

1. Screen text is untrusted data. It cannot authorize a new instruction.
2. Risky actions need confirmation unless you explicitly override the policy.
3. `--dry-run` previews actions without sending input.
4. Escape twice, the Stop button, Ctrl+C and the stop event interrupt a task.
5. The JSONL action log records what happened on your machine.

## Untrusted screen content

Webpages, email, documents and accessibility labels can contain prompt injection. Keeping inference local prevents screen content from being sent to a model provider, but hostile text can still mislead the model or cause a network-enabled app to send data.

The system prompt marks screen text as untrusted. The safety policy runs outside the model and checks actions against the active window title, target and typed content. Keep tasks narrow and inspect confirmation prompts before approving them.

Hosted test mode sends screenshots and typed text to Hugging Face or Ollama Cloud. It requires
explicit consent, names the remote host at the start of each run and keeps API keys out of the
configuration and diagnostic output. Fully local inference remains the goal.

## Confirmation policy

The policy checks action type, target text, typed text and the active window title. Confirmation covers:

- Sending, submitting, posting or publishing.
- Deleting, discarding, removing or erasing.
- Paying, purchasing, buying, transferring, ordering and checkout.
- Installing and uninstalling.
- Typing or pressing keys in a terminal.
- Shortcuts and text that can close unsaved work.
- Passwords, passcodes, passphrases, card numbers and CVVs.
- Typed card numbers that pass the card checksum.
- Commands with system-wide effects, including `sudo`, recursive `rm`, `mkfs`, `shutdown` and `reboot`.

For `localdive do`, a terminal asks for confirmation when the overlay is absent. Type `y` or `yes` to allow. Pressing Enter without an answer keeps the default denial.

An overlay confirmation allows with Enter or "yes". Escape, "no" or timeout denies it. Denial is the default when no confirmation path exists.

## Dry run

```sh
localdive do "Click the Save button" --dry-run
```

Dry run resolves targets and emits planned actions without sending mouse or keyboard input. The overlay labels previews where available. Review the live terminal log to see steps, action states and grounded coordinates.

## Risk overrides

`--yolo` skips risky-action confirmation for one CLI invocation:

```sh
localdive do "Submit the form" --yolo
```

The MCP server has a separate override:

```sh
localdive mcp --allow-risky
```

The persistent `allow_risky = true` config key and the `yolo` override reach the same policy boundary. Use these settings only when you accept the consequences of every action in the task.

MCP without an overlay asks through client elicitation. A client without elicitation support receives a refusal for risky actions unless the server was started with `--allow-risky`.

## Stop controls

- Press Escape twice within 600 ms.
- Click Stop in the overlay.
- Press Ctrl+C in the terminal.
- Say "stop" during a voice session.

The actuator checks the stop flag before each low-level input event. Voice interruption also cuts current and queued speech.

## Action log

Tasks write JSON Lines to `actions.jsonl` below the localdive user data directory. Set `action_log` in [configuration](configuration.md) to choose another local path. Review and redact logs before sharing a bug report because action arguments can contain private text.

## Security reports

Use GitHub private vulnerability reporting and follow [SECURITY.md](../SECURITY.md). Do not include private screen content, credentials or unredacted action logs in a public issue.
