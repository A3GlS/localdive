# localdive and other computer-use tools

This comparison was checked on December 14, 2026. Products and licenses change, so follow the linked sources when making a decision. localdive is independent and has no affiliation with OpenAI or the other projects listed here.

## OpenAI Skydive

The Skydive rows are limited to the launch facts in the product design.

| | localdive | OpenAI Skydive |
|---|---|---|
| Launch platform | Windows, macOS, Linux | ChatGPT desktop app for macOS |
| Price | Free, Apache-2.0 | Pro plans at $100 or $500 per month; Business Premium users are also eligible |
| Regions | No region lock | Pro rollout excludes the EEA, UK and Switzerland at launch |
| Model execution | A local decision model picks actions; language and grounding models handle words and targets | OpenAI GPT-6 family in the cloud |
| Data path | Local screen and audio processing with local endpoints | Screen images and audio stream to OpenAI |
| Source | Apache-2.0 | No source release is listed in the cited launch facts |
| Agent integration | MCP server and Hermes Agent plugin | No MCP interface is listed in the cited launch facts |
| Interaction | Do, Show me, text and local voice | Screen control by voice or typing |

Skydive launched on December 14, 2026. OpenAI describes clicking, typing and app navigation driven by voice or text. Its documented stop controls are an on-screen button and Escape twice, and cursor speed is adjustable.

Choose Skydive when you have an eligible account and want OpenAI's managed macOS experience. Choose localdive when local execution, three desktop platforms, an open license or agent integration matter more. No speed or task-quality equivalence is claimed.

Source: [OpenAI's Skydive announcement](https://openai.com/index/meet-skydive).

## Open source and self-hosted alternatives

A local executor can still call a cloud model. An MCP client also has a different role from an MCP server. The table separates those boundaries.

| Project | Platform and scope | Local model path | Integration and main distinction |
|---|---|---|---|
| [Clicky](https://github.com/farzaa/clicky) | MIT; macOS 14.2+; screenshot-grounded companion and tutor | Documented pipeline uses Claude, AssemblyAI and ElevenLabs through a Cloudflare Worker | Voice guidance. Its repo is distinct from the current HeyClicky service |
| [Agent S](https://github.com/simular-ai/agent-s) | Apache-2.0; macOS, Windows and Linux; native and sandbox modes | Documents an Ollama on-device mode | Direct local computer-use agent with several execution modes |
| [UI-TARS Desktop](https://github.com/ByteDance/UI-TARS-desktop) | Apache-2.0; Windows and macOS desktop and browser tooling | Supports UI-TARS and Seed endpoints; verify the deployment for offline use | Agent TARS can mount MCP servers as a client |
| [Cua](https://github.com/trycua/cua) | Native drivers and local Apple Silicon VMs; core MIT with separately licensed components | Local tools and CUA models; check each component | Computer-use infrastructure, drivers and sandboxes |
| [Bytebot](https://github.com/bytebot-ai/bytebot) | Apache-2.0; Docker-hosted Ubuntu 22.04/XFCE guest | Ollama through LiteLLM | Automates a guest desktop rather than native apps across the three host systems |
| [Browser Use](https://github.com/browser-use/browser-use) | MIT; Chromium browser automation | Supports local models including Ollama | Provides an MCP server for browser work, with a browser-only scope |
| [Windows-MCP](https://github.com/CursorTouch/Windows-MCP) | MIT; Windows 10 and 11 | Caller supplies the model | MCP tools for Windows screenshots, UI state and input |
| [Self-Operating Computer](https://github.com/OthersideAI/self-operating-computer) | MIT; macOS, Windows and Linux with X server | LLaVA through Ollama | Early visual computer-use project; its repository warns about LLaVA error rates |

## How localdive differs from Clicky

The open source Clicky repository centers on a voice companion that teaches with screen context. localdive combines that style of visual guidance with autonomous Do tasks, local STT and TTS, three desktop platforms, an MCP server and a native Hermes plugin. Clicky's documented external speech and model services create a different privacy and offline boundary.

This comparison does not describe every feature of the separate HeyClicky product.

## Selection guide

- For local native computer use with several sandbox choices, evaluate Agent S alongside localdive.
- For a browser-only workflow, Browser Use has a narrower surface than a desktop agent.
- For a Windows-only MCP toolset supplied by your own agent, Windows-MCP is a direct option.
- For a containerized Ubuntu worker, Bytebot fits a guest-desktop model.
- For computer-use drivers and VM infrastructure, evaluate Cua and its component licenses.
- For local models, Do and Show me modes, voice, MCP and Hermes in one package, try localdive.

Read each project's current documentation and test the exact workflow you need. Feature names alone do not establish task reliability, offline behavior or license compatibility.
