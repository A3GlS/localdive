"""Finds the model server, and tells which models of a profile it still needs."""

from __future__ import annotations

import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from localdive.config import (
    config_path,
    load_config,
    profile_config,
    resolve_decider,
)
from localdive.providers.detect import RuntimeInfo

_LOAD = {
    "lmstudio": "Download and load them in LM Studio",
    "llama.cpp": "Start llama-server with them",
    "mlx-vlm": "Start mlx_vlm.server with them",
    "vllm": "Start vLLM with them",
}


class NoRuntime(RuntimeError):
    """No model server answers. fix says how to get one."""

    def __init__(self, message: str, fix: str) -> None:
        super().__init__(message)
        self.fix = fix


@dataclass(frozen=True)
class Plan:
    """What a profile means on one model server."""

    profile: str
    server: RuntimeInfo
    config: dict[str, Any]
    missing: list[str]

    @property
    def pulls(self) -> bool:
        """Only Ollama downloads a model when it is asked to."""
        return self.server.runtime == "ollama"

    @property
    def fix(self) -> str:
        how = _LOAD.get(self.server.runtime, "Install them")
        return f"{how}: {', '.join(self.missing)}. Then run this command again."

    @property
    def loading(self) -> str:
        """Why nothing can be said about the models yet, or an empty text."""
        if self.server.runtime == "llama.cpp" and not self.server.models:
            return "llama.cpp is still loading its model. Run this command again in a moment."
        return ""


def plan(profile: str, servers: list[RuntimeInfo]) -> Plan:
    """Use the server that has all models of the profile, else Ollama, else the first one."""
    plans = [_plan(profile, server) for server in servers]
    if not plans:
        raise no_runtime()
    return min(plans, key=lambda item: (bool(item.missing), not item.pulls))


def _plan(profile: str, server: RuntimeInfo) -> Plan:
    if server.runtime == "ollama":
        config = profile_config(profile)
    else:
        config = profile_config(profile, server.runtime, server.models)
    missing = [name for name in models_of(config) if not _has(server, name)]
    return Plan(profile, server, config, missing)


def models_of(config: dict[str, Any]) -> list[str]:
    """The language, vision and decision model, each once."""
    roles = (config["brain"], config.get("eyes") or {}, resolve_decider(config))
    return list(dict.fromkeys(str(role["model"]) for role in roles if role.get("model")))


def _has(server: RuntimeInfo, model: str) -> bool:
    return bool({model, f"{model}:latest"} & set(server.models))


def no_runtime() -> NoRuntime:
    """Tell a missing Ollama from one that is not running."""
    app = Path("/Applications/Ollama.app")
    if shutil.which("ollama") or (sys.platform == "darwin" and app.exists()):
        start = "Run 'ollama serve'" if sys.platform == "linux" else "Open the Ollama app"
        return NoRuntime("Ollama is installed but not running.", f"{start}. Then try again.")
    get = "Install it from https://ollama.com/download"
    if sys.platform == "linux":
        get = "Install it with: curl -fsSL https://ollama.com/install.sh | sh"
    return NoRuntime(
        "No model server was found. localdive needs one, and Ollama is the easiest.",
        f"{get}. Then try again. LM Studio, llama.cpp, vLLM and MLX-VLM work too.",
    )


def recommend_profile(ram_gb: float, gpu_gb: float = 0.0, apple_silicon: bool = False) -> str:
    # Systems report a little less than what is built in: 15.6 of 16 GB, 23.99 of 24 GB.
    if gpu_gb >= 23 or (apple_silicon and ram_gb >= 31):
        return "max"
    if ram_gb < 15:
        return "tiny"
    return "balanced"


def too_large(profile: str, ram_gb: float, gpu_gb: float, apple_silicon: bool) -> str:
    """Why a profile does not fit this computer, or an empty text."""
    sizes = {"tiny": 0, "balanced": 1, "max": 2}
    fitting = recommend_profile(ram_gb, gpu_gb, apple_silicon)
    if not ram_gb or sizes.get(profile, 1) <= sizes[fitting]:
        return ""
    return (
        f"{profile} needs more memory than this computer has ({ram_gb:.0f} GB, and {gpu_gb:.0f} GB "
        f"on the graphics card), so it will be slow or fail. "
        f"'localdive models pull {fitting}' fits."
    )


def keep_settings(config: dict[str, Any]) -> Path | None:
    """Carry everything the user set besides the models into the configuration of a profile.

    A file that cannot be read is put aside. Its new place is returned.
    """
    try:
        old = load_config()
        before = profile_config(str(old["profile"]))
    except (OSError, ValueError):
        path = config_path()
        aside = path.with_name(f"{path.name}.broken")
        path.replace(aside)
        return aside
    for key, value in old.items():
        if key in ("profile", "brain", "eyes", "decider"):
            continue
        if key in ("stt", "tts") and value == before[key]:
            continue
        config[key] = value
    return None
