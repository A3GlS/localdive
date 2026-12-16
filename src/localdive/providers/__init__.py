from typing import Any

from localdive.interfaces import Brain
from localdive.providers.detect import RuntimeInfo, detect_runtimes
from localdive.providers.ollama import ModelEvent, OllamaBrain, OllamaClient
from localdive.providers.openai_compat import OpenAICompatBrain, ProviderError

RUNTIME_URLS = {
    "ollama": "http://127.0.0.1:11434",
    "lmstudio": "http://127.0.0.1:1234/v1",
    "llama.cpp": "http://127.0.0.1:8080/v1",
    "mlx-vlm": "http://127.0.0.1:8080/v1",
    "vllm": "http://127.0.0.1:8000/v1",
}


def make_brain(
    settings: dict[str, Any], *, role: str = "brain", on_event: ModelEvent | None = None
) -> Brain:
    """Build the client for one configured model. role is brain, eyes or decider."""
    model = settings.get("model")
    if not model:
        raise ProviderError(
            f"No model is configured for the {role}.", "missing", "Run 'localdive setup'."
        )
    runtime = str(settings.get("runtime", "ollama"))
    base_url = str(settings.get("base_url") or RUNTIME_URLS.get(runtime, ""))
    if not base_url:
        raise ProviderError(
            f"The runtime {runtime} of the {role} is unknown and has no address.",
            "unreachable",
            f"Set base_url, or choose one of: {', '.join(RUNTIME_URLS)}.",
        )
    vision = bool(settings.get("vision", True))
    timeout = float(settings.get("timeout", 60.0))
    if runtime == "ollama":
        return OllamaBrain(
            base_url,
            str(model),
            role=role,
            vision=vision,
            context=int(settings.get("context", 4096 if role == "eyes" else 8192)),
            timeout=timeout,
            load_timeout=float(settings.get("load_timeout", 600.0)),
            on_event=on_event,
        )
    return OpenAICompatBrain(base_url, str(model), vision=vision, timeout=timeout)


__all__ = [
    "RUNTIME_URLS",
    "ModelEvent",
    "OllamaBrain",
    "OllamaClient",
    "OpenAICompatBrain",
    "ProviderError",
    "RuntimeInfo",
    "detect_runtimes",
    "make_brain",
]
