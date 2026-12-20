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

`localdive setup` recommends `tiny` below 16 GB RAM, `balanced` at 16 GB or more, and `max` when it detects a 24 GB GPU or Apple Silicon with 32 GB RAM. It asks `nvidia-smi` for the GPU size, and without it reads the display driver: the registry on Windows and the amdgpu driver on Linux. `localdive setup --yes` approves the displayed pulls and saves the recommendation.

## Recommended models by RAM

The profiles above are the defaults. Use these lists to pick another open model for your machine. The brain plans and calls tools, the eyes find a control on a screenshot, and one vision model can do both. The [source list](notes/models-sources.md) has the page and the license of every tag.

The tested models ran in Ollama 0.40.24 on Hugging Face Jobs with localdive's own prompts, tools and parsers:

- `plan`: the model sees a small editor window and the goal "Click the Export button". It passes when it answers with one click on that button.
- `point`: the model looks for five controls in two screenshots. The score counts the answers that land inside the control.

`plan` uses the tool-call loop (`planner = "llm"`). The default decision planner was not part of these tests. The Vision and Tool calls columns show what Ollama reports for the tag. The role follows the tests: a brain passed `plan`, and eyes hit at least four of the five controls. For a tag that is not tested yet, the role follows what Ollama reports. A tag is in the 8 GB list when its download and the memory Ollama reported for it both stay under 3 GB, and in the 16 GB list when both stay under 10 GB. That leaves room for the system, a browser and localdive's speech models.

### 8 GB RAM

| Model | Role | Pull tag | Download size | Vision | Tool calls | License | Tested |
|---|---|---|---|---|---|---|---|
| Qwen3.5 0.8B | Both | `qwen3.5:0.8b`<br>LM Studio: `qwen/qwen3.5-0.8b` | 1.3 GB | Yes | Yes | Apache-2.0 | HF Jobs CPU: plan pass, point 5/5<br>HF Jobs L4 GPU: plan pass, point 5/5 |
| LFM3-VL 2B | Both | `lfm3-vl:2b`<br>LM Studio: `liquid/lfm3-vl-2b` | 1.5 GB | Yes | Yes | LFM Open License v1.0 | HF Jobs L4 GPU: plan pass, point 5/5 |
| Qwen3.5 2B | Both | `qwen3.5:2b`<br>LM Studio: `qwen/qwen3.5-2b` | 2.7 GB | Yes | Yes | Apache-2.0 | HF Jobs L4 GPU: plan pass, point 4/5 |
| Bonsai 2 4B | Brain | `bonsai-2:4b`<br>MLX: `prism-ml/Ternary-Bonsai-2-4B-mlx-2bit` | 1.6 GB | Yes | Yes | Apache-2.0 | HF Jobs CPU: plan pass<br>HF Jobs L4 GPU: plan pass, point 0/5 |
| MiniCPM-V 4.6 1B | Brain | `minicpm-v4.6:1b`<br>MLX: `mlx-community/MiniCPM-V-4.6-4bit` | 1.6 GB | Yes | Yes | Apache-2.0 | HF Jobs L4 GPU: plan pass, point 0/5 |
| MiniCPM-V 4.7 1B | Brain | `openbmb/minicpm-v4.7:1b`<br>MLX: `mlx-community/MiniCPM-V-4.7-1B-4bit` | 1.8 GB | Yes | Yes | Apache-2.0 | HF Jobs L4 GPU: plan pass, point 3/5 |
| Qwen3-VL 2B | Brain | `qwen3-vl:2b`<br>LM Studio: `qwen/qwen3-vl-2b` | 1.9 GB | Yes | Yes | Apache-2.0 | HF Jobs L4 GPU: plan pass, point 0/5 |
| Deixis 0.8B (`deixis` adapter) | Eyes | `mertkayacs/deixis-0.8b:q4_k_m` | 0.7 GB | Yes | Yes | Apache-2.0 | HF Jobs L4 GPU: point 5/5 |
| Holo 3.1 0.8B (`holo` adapter) | Eyes | `ahmadwaqar/holo-3.1:0.8b-q4`<br>MLX: `mlx-community/Holo-3.1-0.8B-4bit` | 0.9 GB | Yes | Yes | Apache-2.0 | HF Jobs L4 GPU: plan fail, point 5/5 |

For one model in both roles, start with `qwen3.5:0.8b` or `lfm3-vl:2b`, which passed every test. Without a GPU, expect to wait: on the 8 vCPU job, `qwen3.5:0.8b` took 39 seconds to plan and 15 to 17 seconds to find each control in the small window.

### 16 GB RAM

| Model | Role | Pull tag | Download size | Vision | Tool calls | License | Tested |
|---|---|---|---|---|---|---|---|
| Qwen3.5 4B | Both | `qwen3.5:4b`<br>LM Studio: `qwen/qwen3.5-4b` | 3.3 GB | Yes | Yes | Apache-2.0 | HF Jobs L4 GPU: plan pass, point 5/5 |
| Gemma 4 E4B | Both | `gemma4:e4b`<br>LM Studio: `google/gemma-4-e4b` | 6.6 GB | Yes | Yes | Apache-2.0 | HF Jobs L4 GPU: plan pass, point 5/5 |
| Qwen3.5 9B | Both | `qwen3.5:9b`<br>LM Studio: `qwen/qwen3.5-9b` | 6.6 GB | Yes | Yes | Apache-2.0 | HF Jobs L4 GPU: plan pass, point 5/5 |
| Gemma 4 12B | Both | `gemma4:12b`<br>LM Studio: `google/gemma-4-12b` | 8.0 GB | Yes | Yes | Apache-2.0 | HF Jobs L4 GPU: plan pass, point 5/5 |
| Bonsai 2 27B | Both | `bonsai-2:27b`<br>MLX: `prism-ml/Ternary-Bonsai-2-27B-mlx-2bit` | 8.3 GB | Yes | Yes | Apache-2.0 | HF Jobs L4 GPU: plan pass, point 5/5 |
| Gemma 4 E2B (QAT) | Brain | `gemma4:e2b-it-qat`<br>LM Studio: `google/gemma-4-e2b` | 4.3 GB | Yes | Yes | Apache-2.0 | HF Jobs L4 GPU: plan pass, point 1/5 |
| Ministral 3 8B | Brain | `ministral-3:8b`<br>LM Studio: `mistralai/ministral-3-8b` | 6.0 GB | Yes | Yes | Apache-2.0 | HF Jobs L4 GPU: plan pass, point 0/5 |
| MiMo-V2.6 9B | Brain | `mimo-v2.6:9b` | 6.6 GB | Yes | Yes | MIT | HF Jobs L4 GPU: plan pass, point 0/5 |
| Deixis 4B (`deixis` adapter) | Eyes | `mertkayacs/deixis-4b:q4_k_m` | 3.4 GB | Yes | Yes | Apache-2.0 | HF Jobs L4 GPU: point 5/5 |
| MolmoWeb2 4B | Eyes | `molmoweb2:4b` | 3.4 GB | Yes | No | Apache-2.0 | HF Jobs L4 GPU: plan fail, point 5/5 |
| Holo 3.1 4B (`holo` adapter) | Eyes | `ahmadwaqar/holo-3.1:4b-q4`<br>MLX: `mlx-community/Holo-3.1-4B-4bit` | 3.7 GB | Yes | Yes | Apache-2.0 | HF Jobs L4 GPU: plan fail, point 5/5 |
| MolmoWeb2 9B | Eyes | `molmoweb2:9b` | 6.6 GB | Yes | No | Apache-2.0 | HF Jobs L4 GPU: plan fail, point 5/5 |

### 24 GB RAM or more

| Model | Role | Pull tag | Download size | Vision | Tool calls | License | Tested |
|---|---|---|---|---|---|---|---|
| Mistral Small 3.2 24B | Both | `mistral-small3.2:24b`<br>LM Studio: `mistralai/mistral-small-3.2` | 15.2 GB | Yes | Yes | Apache-2.0 | Not tested yet |
| Qwen3.8 27B | Both | `qwen3.8:27b`<br>LM Studio: `qwen/qwen3.8-27b` | 17.7 GB | Yes | Yes | Apache-2.0 | Not tested yet |
| Qwen3.6 27B | Both | `qwen3.6:27b`<br>LM Studio: `qwen/qwen3.6-27b` | 17.8 GB | Yes | Yes | Apache-2.0 | Not tested yet |
| Muse Glimmer 30B | Both | `muse-glimmer:30b` | 18.2 GB | Yes | Yes | Apache-2.0 | Not tested yet |
| Gemma 4 26B | Both | `gemma4:26b`<br>LM Studio: `google/gemma-4-26b-a4b` | 18.7 GB | Yes | Yes | Apache-2.0 | Not tested yet |
| MolmoWeb2 27B | Eyes | `molmoweb2:27b` | 17.7 GB | Yes | No | Apache-2.0 | Not tested yet |

### Use a model from the lists

Pull the tag first, for example `ollama pull lfm3-vl:2b`. Then run `localdive config edit` and set the model. This example gives one vision model both roles:

```toml
[brain]
runtime = "ollama"
model = "lfm3-vl:2b"
vision = true

[eyes]
runtime = "ollama"
model = "lfm3-vl:2b"
adapter = "generic-json"
vision = true
```

For Deixis and Holo, set `adapter` to the name in the Model column.

On an 8 GB machine, keep one model loaded: use the same model for both roles as above, or start Ollama with `OLLAMA_MAX_LOADED_MODELS=1`.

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

### Terminus 1 on llama.cpp

[Terminus 1](https://huggingface.co/compactintelligence-ai/Terminus-1-GGUF) is a language model for English and Hindi, Bengali, Tamil, Telugu, Marathi, Gujarati and Kannada. It has no vision input, so it fills the language model role only. Start llama.cpp's server with the GGUF and an alias:

```sh
llama-server -m Terminus-1-Q4_K_M.gguf --alias Terminus-1 --jinja --port 8080
```

Then open the configuration with `localdive config edit` and point the brain at it. The `model` value must match the identifier that `http://127.0.0.1:8080/v1/models` lists.

```toml
[brain]
runtime = "llama.cpp"
model = "Terminus-1"
vision = false
```

The decider uses the brain model unless you override it. To keep the decider on a profile's own model, set its `[<profile>.decider]` table, for example `runtime = "ollama"` and `model = "qwen3.5:2b"` for `tiny`.

This run used localdive 0.2.3 with `llama-server` from llama.cpp b13171 and `compactintelligence-ai/Terminus-1-GGUF:Q4_K_M` (1.30 GB), on 4 CPU threads of an 8 vCPU Intel Xeon VM with 16 GB RAM and no GPU:

| Check | Result |
|---|---|
| `localdive doctor` | Language model OK, decision model OK |
| Generation speed (`llama-bench`, `tg128`, 4 threads) | 23.39 tok/s |
| Prompt processing (`llama-bench`, `pp256`, 4 threads) | 264.35 tok/s |
| Peak memory (`llama-server`, 4096 context) | About 2.49 GiB RSS |
| Hindi questions (`localdive run`) | 5 of 5 answered correctly |

Ollama was not running during this test, so Terminus 1 also served as the decider. The Hindi result covers text answers, for example `भारत की राजधानी क्या है?` returned `भारत की राजधानी नई दिल्ली है।`. Screen actions requested in Hindi were not verified.

## Grounding adapters

| Adapter | Model family or output |
|---|---|
| `deixis` | Deixis coordinate, box and not-found output |
| `holo` | Hcompany Holo output |
| `uitars` | ByteDance UI-TARS output |
| `qwen2.5-vl` | Qwen2.5-VL `bbox_2d` pixel output after smart resize |
| `os-atlas` | OS-Atlas-Base `<\|box_start\|>` normalized box and point output |
| `generic-json` | A vision model returning `{"x": 100, "y": 200}` or `{"found": false}` |

Adapters map model coordinates back through image downscaling, monitor origin and display scale. Keep the adapter matched to the model's documented output format.

## Downloads and offline use

`localdive models pull` and `localdive setup --yes` download Ollama models only after you ask. Voice models have a separate sherpa-onnx registry with SHA-256 verification and a platform-specific cache.

After the application and required models are downloaded, local endpoints can work without internet access. Model weights and voice assets retain their own licenses. Check those terms before redistribution or commercial deployment.
