import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from PIL import Image

from localdive.interfaces import ModelError
from localdive.providers import make_brain
from localdive.providers.ollama import OllamaBrain
from localdive.providers.openai_compat import parse_tool_call, vision_message

MODEL = "qwen3.5:4b"
USER = [{"role": "user", "content": "Hi"}]


class FakeOllama:
    def __init__(self, answer: Callable[[dict[str, Any]], httpx.Response] | None = None) -> None:
        self.loaded: dict[str, int] = {}
        self.chats: list[dict[str, Any]] = []
        self.timeouts: list[dict[str, float]] = []
        self.answer = answer or (lambda body: reply("Hello"))

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/ps":
            models = [{"name": n, "context_length": c} for n, c in self.loaded.items()]
            return httpx.Response(200, json={"models": models})
        assert request.url.path == "/api/chat"
        body = json.loads(request.content)
        self.chats.append(body)
        self.timeouts.append(request.extensions["timeout"])
        if not body["messages"]:
            self.loaded[body["model"]] = body["options"]["num_ctx"]
            return httpx.Response(200, json={"done": True, "done_reason": "load"})
        return self.answer(body)

    def brain(self, **kwargs: Any) -> OllamaBrain:
        return OllamaBrain(
            "http://127.0.0.1:11434/v1", MODEL, transport=httpx.MockTransport(self), **kwargs
        )


def reply(content: str = "", **message: Any) -> httpx.Response:
    body = {"message": {"role": "assistant", "content": content, **message}, "done": True}
    return httpx.Response(200, json={**body, "done_reason": "stop"})


def test_every_request_disables_reasoning_and_sets_the_context() -> None:
    server = FakeOllama()

    result = server.brain(context=4096).step(USER, [], max_tokens=32)

    load, chat = server.chats
    assert result.content == "Hello"
    assert load["messages"] == []
    assert load["options"]["num_ctx"] == 4096
    assert chat["think"] is False
    assert chat["stream"] is False
    assert chat["keep_alive"] == "30m"
    assert chat["truncate"] is False
    assert chat["options"] == {"temperature": 0, "num_ctx": 4096, "num_predict": 32}


def test_loading_has_its_own_limit_and_is_reported() -> None:
    server = FakeOllama()
    events: list[dict[str, Any]] = []
    brain = server.brain(role="eyes", timeout=20, load_timeout=300, on_event=events.append)

    brain.step(USER, [])
    brain.step(USER, [])

    assert [limit["read"] for limit in server.timeouts] == [300, 20, 20]
    assert all(limit["connect"] == 5 for limit in server.timeouts)
    assert [event["phase"] for event in events] == ["loading", "ready", "call", "call"]
    assert events[0]["role"] == "eyes"
    assert events[0]["model"] == MODEL
    assert events[1]["seconds"] >= 0


def test_a_model_loaded_with_another_context_is_loaded_again() -> None:
    server = FakeOllama()
    server.loaded[MODEL] = 32768

    server.brain(context=8192).step(USER, [])

    assert server.loaded[MODEL] == 8192


def test_images_tools_and_tool_results_use_the_native_format() -> None:
    call = {"function": {"name": "click", "arguments": {"target": "OK"}}}
    server = FakeOllama(lambda body: reply(tool_calls=[call]))
    tools = [{"type": "function", "function": {"name": "click"}}]
    messages = [
        vision_message("Find OK", Image.new("RGB", (2, 2), "white")),
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {"id": "1", "function": {"name": "click", "arguments": '{"target":"OK"}'}}
            ],
        },
        {"role": "tool", "tool_call_id": "1", "content": "done"},
    ]

    result = server.brain().step(messages, tools)

    image, assistant, tool = server.chats[-1]["messages"]
    assert image["content"] == "Find OK"
    assert len(image["images"]) == 1
    assert not image["images"][0].startswith("data:")
    assert assistant["tool_calls"] == [call]
    assert tool["tool_name"] == "click"
    assert server.chats[-1]["tools"] == tools
    assert parse_tool_call(result.tool_calls[0]) == ("click", {"target": "OK"})


def test_schema_is_sent_and_a_broken_answer_is_an_error() -> None:
    schema = {"type": "object", "properties": {"a": {"type": "string"}}}
    server = FakeOllama(lambda body: reply('{"a": "b"}'))

    assert server.brain().step(USER, [], schema=schema).content == '{"a": "b"}'
    assert server.chats[-1]["format"] == schema

    server.answer = lambda body: reply('{"a": "b')
    with pytest.raises(ModelError) as error:
        server.brain().step(USER, [], schema=schema)
    assert error.value.kind == "invalid"


def test_reasoning_that_still_arrives_is_removed() -> None:
    server = FakeOllama(lambda body: reply("<think>\nhm\n</think>\n\nHello"))

    assert server.brain().step(USER, []).content == "Hello"


def test_stream_yields_text() -> None:
    lines = [{"message": {"content": "Hel"}}, {"message": {"content": "lo"}, "done": True}]
    body = "\n".join(json.dumps(line) for line in lines)
    server = FakeOllama(lambda _: httpx.Response(200, text=body))

    assert list(server.brain().stream(USER, [])) == ["Hel", "lo"]
    assert server.chats[-1]["stream"] is True
    assert server.chats[-1]["think"] is False


@pytest.mark.parametrize(
    ("status", "error", "kind", "fix"),
    [
        (404, "model 'qwen3.5:4b' not found", "missing", "ollama pull qwen3.5:4b"),
        (
            400,
            "Multimodal data provided, but model does not support multimodal requests.",
            "unsupported",
            "another model",
        ),
        (
            400,
            "request (9012 tokens) exceeds the available context size (8192 tokens)",
            "unsupported",
            "larger context",
        ),
        (
            500,
            "model requires more system memory (9.1 GiB) than is available (4.0 GiB)",
            "error",
            "localdive setup",
        ),
    ],
)
def test_server_errors_say_what_to_do(status: int, error: str, kind: str, fix: str) -> None:
    server = FakeOllama(lambda body: httpx.Response(status, json={"error": error}))

    with pytest.raises(ModelError) as caught:
        server.brain().step(USER, [])

    assert caught.value.kind == kind
    assert fix in caught.value.fix


@pytest.mark.parametrize(
    ("failure", "kind"), [(httpx.ConnectError, "unreachable"), (httpx.ReadTimeout, "timeout")]
)
def test_connection_failures_have_a_kind_and_a_fix(
    failure: type[httpx.TransportError], kind: str
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise failure("failed", request=request)

    brain = OllamaBrain("http://127.0.0.1:11434", MODEL, transport=httpx.MockTransport(handler))
    with pytest.raises(ModelError) as caught:
        brain.step(USER, [])

    assert caught.value.kind == kind
    assert caught.value.fix


def test_make_brain_picks_the_native_client_for_ollama() -> None:
    brain = make_brain({"runtime": "ollama", "model": "m", "vision": False}, role="eyes")

    assert isinstance(brain, OllamaBrain)
    assert brain.base_url == "http://127.0.0.1:11434"
    assert brain.context == 4096
    assert brain.vision is False
    assert make_brain({"runtime": "ollama", "model": "m"}).context == 8192
