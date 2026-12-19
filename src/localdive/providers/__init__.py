import os
from typing import Any

import httpx

from localdive.config import CONTEXTS
from localdive.interfaces import Brain
from localdive.providers.detect import RuntimeInfo, detect_runtimes
from localdive.providers.ollama import OllamaBrain, OllamaClient
from localdive.providers.openai_compat import (
    ModelEvent,
    OpenAICompatBrain,
    ProviderError,
    vision_message,
)

RUNTIME_URLS = {
    "ollama": "http://127.0.0.1:11434",
    "lmstudio": "http://127.0.0.1:1234/v1",
    "llama.cpp": "http://127.0.0.1:8080/v1",
    "mlx-vlm": "http://127.0.0.1:8080/v1",
    "vllm": "http://127.0.0.1:8000/v1",
}


def _resolve_api_key(settings: dict[str, Any], role: str) -> tuple[str | None, list[str]]:
    """Return (active_api_key, all_secrets_to_redact). Literal api_key wins over api_key_env."""
    secrets: list[str] = []
    literal = settings.get("api_key")
    literal_key = literal.strip() if isinstance(literal, str) and literal.strip() else None
    if literal_key:
        secrets.append(literal_key)

    env_name = str(settings.get("api_key_env") or "").strip()
    env_key: str | None = None
    if env_name:
        env_val = os.environ.get(env_name, "").strip()
        if env_val:
            env_key = env_val
            secrets.append(env_val)
        elif not literal_key:
            raise ProviderError(
                f"The {role} expects an API key in environment variable {env_name}, "
                "which is not set.",
                "missing",
                f"Set {env_name} in your environment and try again.",
            )
    return (literal_key or env_key), secrets


def make_brain(
    settings: dict[str, Any],
    *,
    role: str = "brain",
    on_event: ModelEvent | None = None,
    transport: httpx.BaseTransport | None = None,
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
    if "://" not in base_url:
        base_url = f"http://{base_url}"
    options: dict[str, Any] = {
        "role": role,
        "vision": bool(settings.get("vision", True)),
        "context": int(settings.get("context", CONTEXTS[role])),
        "timeout": float(settings.get("timeout", 60.0)),
        "load_timeout": float(settings.get("load_timeout", 600.0)),
        "on_event": on_event,
        "transport": transport,
    }
    if runtime == "ollama":
        if "num_gpu" in settings and settings["num_gpu"] is not None:
            options["num_gpu"] = int(settings["num_gpu"])
        return OllamaBrain(base_url, str(model), **options)
    api_key, secrets = _resolve_api_key(settings, role)
    return OpenAICompatBrain(
        base_url,
        str(model),
        api_key=api_key,
        secrets=secrets,
        prefer_ipv4=bool(settings.get("prefer_ipv4", False)),
        **options,
    )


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
    "vision_message",
]
