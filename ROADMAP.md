# Roadmap

This roadmap records planned phases and dependencies. Items move only after their behavior is verified on the named platforms.

## Current foundation

- Local brain and grounding through OpenAI-compatible endpoints.
- Do and Show me modes with risk confirmation and dry-run previews.
- Windows, macOS and Linux X11 capture and input.
- Local STT, TTS, VAD and push-to-talk components.
- MCP server and native Hermes Agent plugin.
- GitHub and local-wheel installers.

## Next: release and verification

- Publish the first PyPI release and enable the `uvx localdive` installation path.
- Verify the overlay, voice session and global hotkeys together on all three operating systems.
- Add the recorded README demonstration with OS, model, hardware and edit details.
- Publish clean-machine installation results and hardware-specific model measurements.
- Complete the Hermes catalog entry with its release SHA and version.
- Add signed platform artifacts and checksums where the release pipeline supports them.

## Next: desktop coverage

- Add native Wayland capture and input through the XDG RemoteDesktop portal and a ydotool backend.
- Expand display testing for scaling, rotation, multiple monitors and keyboard layouts.
- Add more recorded integration workflows for standard and elevated Windows apps.
- Test reduced-motion behavior and additional accessibility configurations in the overlay.

## Later: interaction and agent capabilities

- Add an opt-in always-on wake word without changing the push-to-talk default.
- Expand multilingual speech profiles and publish their model licenses and hardware results.
- Add accessibility-tree perception alongside screenshots, with scoped app and window controls.
- Evaluate more local brain and grounding models with recorded task success, unintended actions and stop latency.
- Add scoped workflows for a selected app, folder, time budget or action budget.

## Explicitly outside this release

- Mobile apps.
- A browser extension.
- Cloud accounts and telemetry.
- Claims of speed or task-quality superiority over OpenAI Skydive without matched public tests.

Propose changes through [GitHub Discussions](https://github.com/EschatiaLabs/localdive/discussions). For small, scoped work, see [good first issues](https://github.com/EschatiaLabs/localdive/labels/good%20first%20issue).
