# Hosted test mode

Hosted test mode lets you try localdive with an API key when local inference is unavailable. It
sends screenshots and typed text to the selected provider. Fully local inference remains the goal.

## Hugging Face

Set `HF_TOKEN` in the environment, then save the preset:

```sh
localdive setup --hosted hf --yes
```

The preset uses `https://router.huggingface.co/v1`. The configuration stores `HF_TOKEN`, the
variable name. The token value stays in the environment.

## Ollama Cloud

Set `OLLAMA_API_KEY` in the environment, then save the preset:

```sh
localdive setup --hosted ollama --yes
```

The preset uses `https://ollama.com/v1`. The configuration stores `OLLAMA_API_KEY`, the variable
name. The key value stays in the environment.

Without `--yes`, setup asks before saving either preset. Each run prints the remote host. MCP and
Hermes runs can record consent with `LOCALDIVE_HOSTED_CONSENT=1`.

## Model probe

The probe used a generated 1280 x 800 web form. Its blue `Launch audit` button occupied pixels
850 to 1060 horizontally and 620 to 700 vertically. Each candidate received the image and the
generic JSON grounding prompt once through its OpenAI-compatible chat endpoint. A pass required a
returned point inside that button.

| Provider | Model | Result | Call latency | Measured response |
| --- | --- | --- | ---: | --- |
| Hugging Face | `Qwen/Qwen3-VL-8B-Instruct` | Fail | 0.39 s | HTTP 402, prepaid credits required |
| Hugging Face | `Qwen/Qwen3.5-9B` | Fail | 0.23 s | HTTP 402, prepaid credits required |
| Hugging Face | `Qwen/Qwen3.6-35B-A3B` | Fail | 0.24 s | HTTP 402, prepaid credits required |
| Hugging Face | `google/gemma-4-31B-it` | Fail | 0.15 s | HTTP 402, prepaid credits required |
| Ollama Cloud | `kimi-k3` | Fail | 0.31 s | HTTP 429, weekly usage limit reached |
| Ollama Cloud | `glm-5.4` | Fail | 0.27 s | HTTP 429, weekly usage limit reached |
| Ollama Cloud | `gemma4:31b` | Fail | 0.29 s | HTTP 429, weekly usage limit reached |
| Ollama Cloud | `mistral-large-4` | Fail | 0.27 s | HTTP 429, weekly usage limit reached |

Both `GET /v1/models` calls succeeded before the inference probe. The Hugging Face catalog listed
image input, tool calls and structured output for the selected Qwen models. Ollama Cloud's model
metadata listed vision and tool capabilities for `gemma4:31b`. The presets use those advertised
capabilities, but this run did not validate model output because every inference request was
rejected before execution.

## Privacy

Hosted test mode sends screen captures and typed text to Hugging Face or Ollama Cloud. Review the
provider's data terms before using private material. Use a standard local profile when screen data
must stay on your computer.
