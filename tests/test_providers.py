import json
from typing import Any

import httpx
import pytest
from PIL import Image

from localdive.providers.detect import detect_runtimes
from localdive.providers.ollama import OllamaClient
from localdive.providers.openai_compat import (
    OpenAICompatBrain,
    ProviderError,
    parse_tool_call,
    vision_message,
)


def test_openai_compat_sends_images_and_tools() -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "one",
                                    "type": "function",
                                    "function": {
                                        "name": "click",
                                        "arguments": '{"target":"OK"}',
                                    },
                                }
                            ],
                        }
                    }
                ]
            },
        )

    brain = OpenAICompatBrain(
        "http://127.0.0.1:1234/v1",
        "test-model",
        transport=httpx.MockTransport(handler),
    )
    message = vision_message("Find OK", Image.new("RGB", (2, 2), "white"))
    reply = brain.step([message], [{"type": "function", "function": {"name": "click"}}])

    assert seen["model"] == "test-model"
    assert seen["tool_choice"] == "auto"
    image_url = seen["messages"][0]["content"][1]["image_url"]["url"]
    assert image_url.startswith("data:image/png;base64,")
    assert parse_tool_call(reply.tool_calls[0]) == ("click", {"target": "OK"})


def test_openai_compat_reports_server_down() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    brain = OpenAICompatBrain(
        "http://127.0.0.1:9999/v1",
        "test-model",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(ProviderError, match="Cannot connect"):
        brain.step([], [])


def test_openai_compat_streams_text_deltas() -> None:
    seen: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(json.loads(request.content))
        body = (
            'data: {"choices":[{"delta":{"content":"Hello"}}]}\n\n'
            'data: {"choices":[{"delta":{"content":" there"}}]}\n\n'
            "data: [DONE]\n\n"
        )
        return httpx.Response(200, text=body)

    brain = OpenAICompatBrain(
        "http://127.0.0.1:1234/v1",
        "test-model",
        transport=httpx.MockTransport(handler),
    )

    assert list(brain.stream([{"role": "user", "content": "Hi"}], [])) == [
        "Hello",
        " there",
    ]
    assert seen["stream"] is True


def test_detect_runtimes_and_models() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.port == 11434:
            return httpx.Response(200, json={"models": [{"name": "eyes:latest"}]})
        if request.url.port == 1234:
            return httpx.Response(200, json={"data": [{"id": "brain"}]})
        raise httpx.ConnectError("down", request=request)

    found = detect_runtimes(transport=httpx.MockTransport(handler))

    assert [(item.runtime, item.models) for item in found] == [
        ("ollama", ["eyes:latest"]),
        ("lmstudio", ["brain"]),
    ]
    assert all(item.base_url.startswith("http://127.0.0.1:") for item in found)


def test_ollama_list_and_pull_progress() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "eyes:latest"}]})
        assert json.loads(request.content)["model"] == "eyes:latest"
        lines = b'{"status":"downloading","completed":5}\n{"status":"success"}\n'
        return httpx.Response(200, content=lines)

    client = OllamaClient(transport=httpx.MockTransport(handler))
    updates: list[dict[str, Any]] = []

    assert client.list_models() == ["eyes:latest"]
    client.pull("eyes:latest", updates.append)
    assert updates == [
        {"status": "downloading", "completed": 5},
        {"status": "success"},
    ]


def test_ollama_pull_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b'{"error":"model unavailable"}\n')

    client = OllamaClient(transport=httpx.MockTransport(handler))
    with pytest.raises(ProviderError, match="model unavailable"):
        client.pull("missing")


def test_detect_shared_port_once_and_continue_to_vllm() -> None:
    ports: list[int | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        ports.append(request.url.port)
        if request.url.port == 8080:
            return httpx.Response(200, json={"data": [{"id": "local"}]})
        if request.url.port == 8000:
            return httpx.Response(200, json={"data": [{"id": "first"}, {"id": "second"}]})
        raise httpx.ConnectError("offline", request=request)

    found = detect_runtimes(transport=httpx.MockTransport(handler))

    assert ports.count(8080) == 1
    assert [(item.runtime, item.base_url, item.models) for item in found] == [
        ("llama.cpp", "http://127.0.0.1:8080/v1", ["local"]),
        ("vllm", "http://127.0.0.1:8000/v1", ["first", "second"]),
    ]
