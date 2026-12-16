import json
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import httpx

from localdive.interfaces import BrainReply
from localdive.providers.openai_compat import ProviderError, parse_tool_call, strip_reasoning

ProgressCallback = Callable[[dict[str, Any]], None]
ModelEvent = Callable[[dict[str, Any]], None]

CONNECT_TIMEOUT = 5.0
KEEP_ALIVE = "30m"


def _native_messages(messages: list[dict]) -> list[dict[str, Any]]:
    """Convert OpenAI style messages: images, tool arguments and tool names differ."""
    names: dict[str, str] = {}
    converted: list[dict[str, Any]] = []
    for message in messages:
        content = message.get("content") or ""
        item: dict[str, Any] = {"role": message["role"], "content": content}
        if isinstance(content, list):
            item["content"] = "\n".join(p["text"] for p in content if p["type"] == "text")
            item["images"] = [
                p["image_url"]["url"].partition(",")[2]
                for p in content
                if p["type"] == "image_url"
            ]
        for call in message.get("tool_calls") or []:
            name, arguments = parse_tool_call(call)
            names[str(call.get("id"))] = name
            item.setdefault("tool_calls", []).append(
                {"function": {"name": name, "arguments": arguments}}
            )
        if message["role"] == "tool":
            item["tool_name"] = names.get(str(message.get("tool_call_id")), "")
        converted.append(item)
    return converted


class OllamaBrain:
    """One model on Ollama's own API, the only one that takes a context size and think."""

    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        role: str = "brain",
        vision: bool = True,
        context: int = 8192,
        timeout: float = 60.0,
        load_timeout: float = 600.0,
        on_event: ModelEvent | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/").removesuffix("/v1")
        self.model = model
        self.role = role
        self.vision = vision
        self.context = context
        self.timeout = timeout
        self.load_timeout = load_timeout
        self._on_event = on_event
        self._client = httpx.Client(
            timeout=httpx.Timeout(timeout, connect=CONNECT_TIMEOUT), transport=transport
        )

    def load(self) -> float:
        """Load the model if it is not in memory with this context. Returns the seconds it took."""
        name = self.model if ":" in self.model else f"{self.model}:latest"
        with self._errors("checking its loaded models", self.timeout):
            response = self._client.get(f"{self.base_url}/api/ps")
            response.raise_for_status()
            for entry in response.json()["models"]:
                # Servers before 0.10 do not report the context, so trust that it fits.
                if entry["name"] == name and entry.get("context_length") in (None, self.context):
                    return 0.0
        self._emit("loading")
        started = time.monotonic()
        limit = httpx.Timeout(self.load_timeout, connect=CONNECT_TIMEOUT)
        with self._errors(f"loading {self.model}", self.load_timeout):
            response = self._client.post(
                f"{self.base_url}/api/chat", json=self._payload([], None), timeout=limit
            )
            response.raise_for_status()
        seconds = time.monotonic() - started
        self._emit("ready", seconds)
        return seconds

    def step(
        self,
        messages: list[dict],
        tools: list[dict],
        *,
        schema: dict[str, Any] | None = None,
        max_tokens: int | None = None,
    ) -> BrainReply:
        self.load()
        payload = self._payload(_native_messages(messages), max_tokens)
        if tools:
            payload["tools"] = tools
        if schema is not None:
            payload["format"] = schema
        started = time.monotonic()
        with self._errors(f"waiting for {self.model} to answer", self.timeout):
            response = self._client.post(f"{self.base_url}/api/chat", json=payload)
            response.raise_for_status()
            data = response.json()
            message = data["message"]
            content = strip_reasoning(message.get("content") or "")
            if schema is not None:
                json.loads(content)
        self._emit("call", time.monotonic() - started)
        return BrainReply(
            content=content or None, tool_calls=message.get("tool_calls") or [], raw=data
        )

    def stream(self, messages: list[dict], tools: list[dict]) -> Iterator[str]:
        """Yield the text of the answer while it is written."""
        self.load()
        payload = {**self._payload(_native_messages(messages), None), "stream": True}
        if tools:
            payload["tools"] = tools
        started = time.monotonic()
        with (
            self._errors(f"waiting for {self.model} to answer", self.timeout),
            self._client.stream("POST", f"{self.base_url}/api/chat", json=payload) as response,
        ):
            if response.is_error:
                response.read()
            response.raise_for_status()
            for line in response.iter_lines():
                data = json.loads(line)
                if data.get("error"):
                    raise ProviderError(f"{self.model} stopped with an error: {data['error']}")
                if content := data["message"].get("content"):
                    yield content
        self._emit("call", time.monotonic() - started)

    def _payload(self, messages: list[dict[str, Any]], max_tokens: int | None) -> dict[str, Any]:
        return {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "think": False,
            "keep_alive": KEEP_ALIVE,
            "truncate": False,
            "options": {
                "temperature": 0,
                "num_ctx": self.context,
                "num_predict": max_tokens or 1024,
            },
        }

    def _emit(self, phase: str, seconds: float = 0.0) -> None:
        if self._on_event is not None:
            self._on_event(
                {"role": self.role, "model": self.model, "phase": phase, "seconds": seconds}
            )

    @contextmanager
    def _errors(self, doing: str, limit: float) -> Iterator[None]:
        try:
            yield
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise ProviderError(
                f"Cannot connect to Ollama at {self.base_url}.",
                "unreachable",
                "Start Ollama, or set base_url if it runs on another address.",
            ) from exc
        except httpx.TimeoutException as exc:
            raise ProviderError(
                f"Ollama took longer than {limit:g} seconds while {doing}.",
                "timeout",
                "Close other programs that use a lot of memory, or choose a smaller profile with "
                "'localdive setup'.",
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise self._status_error(exc.response) from exc
        except httpx.RequestError as exc:
            raise ProviderError(
                f"The connection to Ollama broke while {doing}: {exc}",
                "unreachable",
                "Check that Ollama is still running and try again.",
            ) from exc
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ProviderError(
                f"The server at {self.base_url} sent an unusable answer while {doing}: {exc}",
                "invalid",
                "Try again. If it repeats, check that base_url points to Ollama and update it.",
            ) from exc

    def _status_error(self, response: httpx.Response) -> ProviderError:
        try:
            detail = str(response.json()["error"])
        except (ValueError, KeyError, TypeError):
            detail = response.text[:300].strip()
        lowered = detail.lower()
        if response.status_code == 404 and "model" in lowered:
            return ProviderError(
                f"The model {self.model} is not installed in Ollama.",
                "missing",
                f"Run 'ollama pull {self.model}'.",
            )
        if response.status_code == 404:
            return ProviderError(
                f"The server at {self.base_url} is not Ollama.",
                "unreachable",
                "Set base_url to the Ollama address, or set runtime to the server you use.",
            )
        if "memory" in lowered:
            return ProviderError(
                f"{self.model} does not fit in memory: {detail}",
                "error",
                "Close other programs, or choose a smaller profile with 'localdive setup'.",
            )
        if "context size" in lowered or "context length" in lowered:
            return ProviderError(
                f"The request is too long for {self.model}: {detail}",
                "unsupported",
                f"Set a larger context for the {self.role} in the configuration.",
            )
        if "not support" in lowered:
            return ProviderError(
                f"{self.model} cannot do this: {detail}",
                "unsupported",
                f"Choose another model for the {self.role}.",
            )
        return ProviderError(
            f"Ollama returned HTTP {response.status_code}: {detail}",
            "error",
            "Update Ollama and try again. Its log has the details.",
        )

    def close(self) -> None:
        self._client.close()


class OllamaClient:
    def __init__(
        self,
        base_url: str = "http://127.0.0.1:11434",
        *,
        timeout: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._client = httpx.Client(timeout=timeout, transport=transport)

    def list_models(self) -> list[str]:
        try:
            response = self._client.get(f"{self.base_url}/api/tags")
            response.raise_for_status()
            data = response.json()
            models = data.get("models", [])
            return [model["name"] for model in models if isinstance(model.get("name"), str)]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise ProviderError(f"Cannot list Ollama models at {self.base_url}: {exc}") from exc

    def pull(self, model: str, progress: ProgressCallback | None = None) -> None:
        try:
            with self._client.stream(
                "POST",
                f"{self.base_url}/api/pull",
                json={"model": model, "stream": True},
                timeout=None,
            ) as response:
                response.raise_for_status()
                for line in response.iter_lines():
                    if not line:
                        continue
                    update = json.loads(line)
                    if update.get("error"):
                        raise ProviderError(str(update["error"]))
                    if progress is not None:
                        progress(update)
        except ProviderError:
            raise
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            raise ProviderError(f"Cannot pull Ollama model {model}: {exc}") from exc

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "OllamaClient":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
