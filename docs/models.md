# Models

localdive gives your Mac, Windows or Linux computer audio computer use on your own machine. You talk, it listens, looks at the screen, clicks and types, and talks back.

Four local parts are swappable, and you can use any subset:

1. **Voice, optional:** a local speech model listens and talks. You can type instead.
2. **Deixis, the clicker and pointer:** sees the screen and points at or clicks the target. The OS accessibility tree supplies element boxes first, and Deixis handles targets it cannot supply.
3. **Decision model:** scores a short list of labeled actions in one forward pass and returns a probability for each option.
4. **Language model, optional:** writes spoken or written answers, text to type and assistant replies.

Use all four as a voice assistant that works your computer, or run only the clicker (Deixis plus a decision model) from the CLI, an MCP client or Hermes. A vision-capable model can fill the language and grounding roles through the `generic-json` adapter.

## Hardware profiles

The tags below come directly from `src/localdive/models.toml`.

| Profile | Hardware guide | Brain and default decider | Vision | Eyes | Adapter |
|---|---|---|---|---|---|
| `tiny` | CPU, 8 GB RAM | `qwen3.5:2b` | Yes | `mertkayacs/deixis-0.8b:q4_k_m` | `deixis` |
| `balanced` | 16 GB RAM | `qwen3.5:4b` | Yes | `mertkayacs/deixis-4b:q4_k_m` | `deixis` |
| `max` | 24 GB GPU or Apple Silicon with 32 GB RAM | `qwen3.5:27b` | Yes | `mertkayacs/deixis-4b:q4_k_m` | `deixis` |
| `hermes` | 16 GB RAM | `hermes3:8b` | No | `mertkayacs/deixis-4b:q4_k_m` | `deixis` |

The default `planner = "decision"` uses each profile's brain model as its decider. No extra model download is needed. The brain client is separate from the decision runtime and writes words only when they are needed. The tiny profile is designed to keep only one model active at a time. The Hermes profile uses the Deixis eyes to supply screen coordinates because its brain has no vision input.

List the profiles before downloading anything:

```sh
localdive models list
```

Pull both Ollama models and select a profile in one step:

```sh
localdive models pull balanced
```

`localdive setup` recommends `tiny` below 16 GB RAM, `balanced` at 16 GB or more, and `max` when it detects a 24 GB GPU or Apple Silicon with 32 GB RAM. `localdive setup --yes` approves the displayed pulls and saves the recommendation.

## Decision models and calibration

A decider receives labeled options and returns first-token logprobs. localdive converts those values into option probabilities and chooses one action without generating free text. Ollama 0.12.11 or newer is required because the decider reads logprobs.

The decider catalog contains these entries:

| Model | Catalog name | Ollama tag | Calibration |
|---|---|---|---|
| Deem-4B | `deem-4b` | `mertkayacs/deem-4b` | `builtin:deem-4b` |
| Karar-4B | `karar-4b` | `mertkayacs/karar-4b` | `builtin:karar-4b` |
| Wähler-4B | `wahler-4b` | `mertkayacs/wahler-4b` | `builtin:wahler-4b` |
| qwen3.5 0.8B | `qwen3.5-0.8b` | `qwen3.5:0.8b` | Uncalibrated |
| qwen3.5 2B | `qwen3.5-2b` | `qwen3.5:2b` | Uncalibrated |
| qwen3.5 4B | `qwen3.5-4b` | `qwen3.5:4b` | Uncalibrated |

Deem-4B is the trained English model, Karar-4B is Turkish and Wähler-4B is German. [Deem-4B](https://huggingface.co/eschatialabs/Deem-4B) is Apache-2.0 licensed. The Qwen entries are stock models. Any other catalog value is treated as a raw Ollama tag, and any runtime model must supply logprobs.

`--decider NAME` on `do` and `run` selects a model for one invocation. The top-level `decider = "deem-4b"` config key sets a saved choice. Both override the profile default. A profile's `[<profile>.decider]` table configures its runtime, model and optional calibration. See [configuration](configuration.md) for an example and the confidence-gate setting.

Calibration applies fitted temperatures to probabilities by decision group. Deem-4B's built-in temperatures were fitted on 3,224 rows of JevAlt held-out decision data. That fitting data contains no GUI data yet, so it does not establish calibrated confidence for desktop actions. Karar-4B and Wähler-4B use `calib-Karar-4B.json` and `calib-Wahler-4B.json` from the same source folder. A model without a fitted temperature produces uncalibrated confidence scores.

The language model is optional. With no brain configured, `run` never routes to `answer`, text to type comes from quotes only and startup continues without a language model.

## Voice models in profiles

| Profile | STT model | TTS model | Voice |
|---|---|---|---|
| `tiny` | `csukuangfj/sherpa-onnx-moonshine-tiny-en-int8` | `csukuangfj/vits-piper-en_US-lessac-low` | `en_US-lessac-low` |
| `balanced` | `csukuangfj/sherpa-onnx-moonshine-base-en-int8` | `csukuangfj/kokoro-int8-multi-lang-v1_1` | `af_heart` |
| `max` | `csukuangfj/sherpa-onnx-moonshine-base-en-int8` | `csukuangfj/kokoro-int8-multi-lang-v1_1` | `af_heart` |
| `hermes` | `csukuangfj/sherpa-onnx-moonshine-base-en-int8` | `csukuangfj/kokoro-int8-multi-lang-v1_1` | `af_heart` |

The shipped profile defaults use `sherpa-onnx` for STT and TTS. VoxCPM from OpenBMB is the other voice option: `voxcpm` 2.0.3 on PyPI, Apache-2.0, with VoxCPM2 as its current model and PyTorch required. It provides natural speech and voice cloning. The lighter sherpa-onnx path uses Kokoro or Piper to speak and Moonshine to listen. See [voice](voice.md) for the downloadable registry and first-use behavior.

## Use an OpenAI-compatible server

localdive detects these loopback servers:

| Runtime | Endpoint |
|---|---|
| Ollama | `http://127.0.0.1:11434/v1` |
| LM Studio | `http://127.0.0.1:1234/v1` |
| llama.cpp | `http://127.0.0.1:8080/v1` |
| mlx-vlm | `http://127.0.0.1:8080/v1` |
| vLLM | `http://127.0.0.1:8000/v1` |

For another server, open the configuration with `localdive config edit` and set `base_url` explicitly. The model value must match the identifier served by that endpoint.

```toml
[brain]
runtime = "custom"
model = "your-brain-model-id"
vision = true
base_url = "http://127.0.0.1:9000/v1"
timeout = 60.0

[eyes]
runtime = "custom"
model = "your-vision-model-id"
adapter = "generic-json"
vision = true
base_url = "http://127.0.0.1:9000/v1"
timeout = 60.0
```

The language and grounding server must accept `/chat/completions` under the configured `/v1` base URL. A custom decider endpoint must return first-token logprobs. Native tool calling and the strict JSON action fallback apply to the older `planner = "llm"` loop.

Use a loopback endpoint to keep screenshots and prompts on your machine. A remote endpoint receives the data you send it.

## Grounding adapters

| Adapter | Model family or output |
|---|---|
| `deixis` | Deixis coordinate, box and not-found output |
| `holo` | Hcompany Holo output |
| `uitars` | ByteDance UI-TARS output |
| `generic-json` | A vision model returning `{"x": 100, "y": 200}` or `{"found": false}` |

Adapters map model coordinates back through image downscaling, monitor origin and display scale. Keep the adapter matched to the model's documented output format.

## Downloads and offline use

`localdive models pull` and `localdive setup --yes` download Ollama models only after you ask. Voice models have a separate sherpa-onnx registry with SHA-256 verification and a platform-specific cache.

After the application and required models are downloaded, local endpoints can work without internet access. Model weights and voice assets retain their own licenses. Check those terms before redistribution or commercial deployment.
