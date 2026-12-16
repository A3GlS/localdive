from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace

import httpx


@dataclass(frozen=True)
class RuntimeInfo:
    runtime: str
    base_url: str
    models: list[str]


@dataclass(frozen=True)
class _RuntimeSpec:
    name: str
    port: int
    path: str


# llama.cpp and MLX-VLM share their default port.
_RUNTIMES = (
    _RuntimeSpec("ollama", 11434, "/api/tags"),
    _RuntimeSpec("lmstudio", 1234, "/v1/models"),
    _RuntimeSpec("llama.cpp", 8080, "/v1/models"),
    _RuntimeSpec("vllm", 8000, "/v1/models"),
)


def detect_runtimes(
    timeout: float = 5.0,
    transport: httpx.BaseTransport | None = None,
) -> list[RuntimeInfo]:
    """Ask every known port at once. timeout is for the answer: a busy server is slow."""
    limits = httpx.Timeout(timeout, connect=1.0)
    with (
        httpx.Client(timeout=limits, transport=transport) as client,
        ThreadPoolExecutor(len(_RUNTIMES)) as pool,
    ):
        found = pool.map(lambda spec: _ask(client, spec), _RUNTIMES)
        return [runtime for runtime in found if runtime is not None]


def _ask(client: httpx.Client, spec: _RuntimeSpec) -> RuntimeInfo | None:
    root = f"http://127.0.0.1:{spec.port}"
    server = RuntimeInfo(spec.name, f"{root}/v1", [])
    try:
        response = client.get(f"{root}{spec.path}")
        data = response.json()
    except (httpx.HTTPError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    if spec.name == "llama.cpp" and response.status_code == 503 and "error" in data:
        return server  # It still loads its model.
    list_key, name_key = ("models", "name") if spec.name == "ollama" else ("data", "id")
    if response.status_code != 200 or not isinstance(data.get(list_key), list):
        return None
    entries = [entry for entry in data[list_key] if isinstance(entry, dict)]
    # llama.cpp always lists its model. MLX-VLM marks what is loaded and can have an empty list.
    if spec.name == "llama.cpp" and (not entries or "loaded" in entries[0]):
        server = replace(server, runtime="mlx-vlm")
    names = [entry[name_key] for entry in entries if isinstance(entry.get(name_key), str)]
    return replace(server, models=names)
