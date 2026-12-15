# Models

localdive separates planning from visual grounding. The **brain** reads the goal and chooses tools. The **eyes** turn a description such as "the blue Send button" into screen coordinates. A vision-capable model can fill both roles through the `generic-json` adapter.

## Hardware profiles

The tags below come directly from `src/localdive/models.toml`.

| Profile | Hardware guide | Brain | Vision | Eyes | Adapter |
|---|---|---|---|---|---|
| `tiny` | CPU, 8 GB RAM | `qwen3.5:2b` | Yes | `mertkayacs/deixis-0.8b:q4_k_m` | `deixis` |
| `balanced` | 16 GB RAM | `qwen3.5:4b` | Yes | `mertkayacs/deixis-4b:q4_k_m` | `deixis` |
| `max` | 24 GB GPU or Apple Silicon with 32 GB RAM | `qwen3.5:27b` | Yes | `mertkayacs/deixis-4b:q4_k_m` | `deixis` |
| `hermes` | 16 GB RAM | `hermes3:8b` | No | `mertkayacs/deixis-4b:q4_k_m` | `deixis` |

The tiny profile is designed to keep only one model active at a time. The Hermes profile uses the Deixis eyes to supply screen coordinates because its brain has no vision input.

List the profiles before downloading anything:

```sh
localdive models list
```

Pull both Ollama models and select a profile in one step:

```sh
localdive models pull balanced
```

`localdive setup` recommends `tiny` below 16 GB RAM, `balanced` at 16 GB or more, and `max` when it detects a 24 GB GPU or Apple Silicon with 32 GB RAM. `localdive setup --yes` approves the displayed pulls and saves the recommendation.

## Voice models in profiles

| Profile | STT model | TTS model | Voice |
|---|---|---|---|
| `tiny` | `csukuangfj/sherpa-onnx-moonshine-tiny-en-int8` | `csukuangfj/vits-piper-en_US-lessac-low` | `en_US-lessac-low` |
| `balanced` | `csukuangfj/sherpa-onnx-moonshine-base-en-int8` | `csukuangfj/kokoro-int8-multi-lang-v1_1` | `af_heart` |
| `max` | `csukuangfj/sherpa-onnx-moonshine-base-en-int8` | `csukuangfj/kokoro-int8-multi-lang-v1_1` | `af_heart` |
| `hermes` | `csukuangfj/sherpa-onnx-moonshine-base-en-int8` | `csukuangfj/kokoro-int8-multi-lang-v1_1` | `af_heart` |

Every profile uses `sherpa-onnx` for STT and TTS. See [voice](voice.md) for the downloadable registry and first-use behavior.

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

The server must accept `/chat/completions` under the configured `/v1` base URL. Native tool calling is preferred. localdive also has a strict JSON action fallback for models without native tool calls.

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
