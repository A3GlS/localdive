from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from PIL import Image

from localdive.config import profile_config, resolve_decider, resolve_model
from localdive.decide import JevDecider, make_decider
from localdive.decide.calibrate import rescale
from localdive.decide.readout import softmax
from localdive.decide.types import Question
from localdive.interfaces import ModelError
from localdive.providers import make_brain

FIXTURES = Path(__file__).parent / "fixtures" / "decide"
OLLAMA_RESPONSE = json.loads((FIXTURES / "ollama_generate.json").read_text(encoding="utf-8"))
OPENAI_RESPONSE = json.loads((FIXTURES / "openai_completions.json").read_text(encoding="utf-8"))
CHOICE = {"action": Question(type="choice", criteria={"left": "Left", "right": "Right"})}


class FakeServer:
    """Answers decisions in order: a table of first tokens, or a JSON text without one."""

    def __init__(self, *answers: dict[str, float] | str) -> None:
        self.answers = list(answers)
        self.bodies: list[dict[str, Any]] = []
        self.paths: list[str] = []
        self.all: list[dict[str, Any]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/api/ps":
            return httpx.Response(
                200, json={"models": [{"name": "test:1b", "context_length": 8192}]}
            )
        if path == "/api/chat" and not json.loads(request.content)["messages"]:
            self.all.append(json.loads(request.content))
            return httpx.Response(200, json={"message": {"content": ""}})
        if path == "/api/v1/models":
            return httpx.Response(404)
        body = json.loads(request.content)
        if body.get("max_tokens") == 1 and "logprobs" not in body:
            return httpx.Response(200, json={"choices": [{"message": {"content": "H"}}]})
        self.bodies.append(body)
        self.all.append(body)
        self.paths.append(path)
        answer = self.answers.pop(0)
        if isinstance(answer, str):
            message = {"message": {"content": answer}}
            return httpx.Response(200, json={**message, "choices": [message]})
        top = [{"token": token, "logprob": value} for token, value in answer.items()]
        rows = [{"token": top[0]["token"], "top_logprobs": top}]
        choice = {"message": {"content": ""}, "logprobs": {"content": rows}}
        return httpx.Response(200, json={"logprobs": rows, "choices": [choice]})

    def decider(self, runtime: str = "ollama", **settings: Any) -> JevDecider:
        decider = make_decider(
            {"runtime": runtime, "model": "test:1b", **settings},
            transport=httpx.MockTransport(self),
        )
        assert isinstance(decider, JevDecider)
        return decider


def test_other_models_are_asked_for_a_letter_in_their_own_template() -> None:
    server = FakeServer({"A": -0.1, "B": -1.5, "C": -2.5}, {" B": -0.05, "A": -3.0})

    decision = server.decider().decide(
        {"window": "Editor"}, {**CHOICE, "confirm": Question(type="noul")}
    )

    assert [field.value for field in decision.fields.values()] == ["left", "yes"]
    assert set(decision.fields["action"].probs) == {"left", "right", "unknown"}
    assert decision.calibrated is False
    assert server.paths == ["/api/chat", "/api/chat"]
    body = server.bodies[0]
    assert body["think"] is False
    assert body["logprobs"] is True
    assert body["top_logprobs"] == 20
    assert body["options"] == {"temperature": 0, "num_ctx": 8192, "num_predict": 1}
    text = body["messages"][1]["content"]
    assert "Question: Action?" in text
    assert "A = left: Left" in text
    assert '"window": "Editor"' in text


@pytest.mark.parametrize("changes", [{}, {"context": 16384, "load_timeout": 900}])
def test_brain_and_decider_never_make_the_server_load_the_model_twice(
    changes: dict[str, Any],
) -> None:
    config = profile_config("balanced")
    config["brain"].update(changes)
    server = FakeServer("Done.", {"A": -0.1, "B": -2.0})
    transport = httpx.MockTransport(server)
    brain = make_brain(config["brain"], transport=transport)
    decider = make_decider(resolve_decider(config), transport=transport)
    assert isinstance(decider, JevDecider)

    assert brain.step([{"role": "user", "content": "Hi"}], []).content == "Done."
    decider.decide({}, CHOICE)

    # Loading, one plan, loading, one decision: what decides about a reload is equal in all four.
    sent = [(body["model"], body["keep_alive"], body["options"]["num_ctx"]) for body in server.all]
    assert len(sent) == 4
    assert set(sent) == {("qwen3.5:4b", "30m", changes.get("context", 8192))}
    assert decider.client.load_timeout == brain.load_timeout == changes.get("load_timeout", 600)
    assert resolve_model(config, "decider")["context"] == sent[0][2]


def test_the_decider_loads_ahead_and_says_why_it_cannot() -> None:
    events: list[dict[str, Any]] = []

    def missing(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/ps":
            return httpx.Response(200, json={"models": []})
        return httpx.Response(404, json={"error": "model 'test:1b' not found"})

    decider = make_decider(
        {"runtime": "ollama", "model": "test:1b"},
        on_event=events.append,
        transport=httpx.MockTransport(missing),
    )

    with pytest.raises(ModelError) as caught:
        decider.load()

    assert caught.value.kind == "missing"
    assert "test:1b" in str(caught.value)
    assert "ollama pull test:1b" in caught.value.fix
    assert events[0]["role"] == "decider"


def test_the_field_is_named_only_where_the_model_needs_it() -> None:
    table = {"A": -0.1, "B": -2.0}
    server = FakeServer(table, table)
    decider = server.decider()

    decider.decide({}, CHOICE)
    decider.decide({}, {"goal_complete": Question(type="noul")})

    texts = [body["messages"][1]["content"] for body in server.bodies]
    assert "Question:" not in texts[0]
    assert "Question: Goal complete?" in texts[1]


def test_models_trained_on_the_jev_format_get_it_as_a_raw_prompt() -> None:
    server = FakeServer({"A": -0.1, "B": -1.5}, {"A": -1.5, "B": -0.05})

    decision = server.decider(prompt="jev").decide({}, {**CHOICE, "ok": Question(type="noul")})

    assert [field.value for field in decision.fields.values()] == ["left", "yes"]
    assert server.paths == ["/api/generate", "/api/generate"]
    first, second = server.bodies
    assert first["raw"] is True
    assert first["prompt"].endswith('"action": "')
    assert '"action": "A"' in second["prompt"]
    assert second["prompt"].endswith('"ok": "')


@pytest.mark.parametrize("runtime", ["lmstudio", "llama.cpp", "vllm", "mlx-vlm"])
def test_decisions_work_on_every_openai_compatible_runtime(runtime: str) -> None:
    server = FakeServer({"A": -2.0, "B": -0.1})

    decision = server.decider(runtime).decide({}, CHOICE)

    assert decision.fields["action"].value == "right"
    assert server.paths == ["/v1/chat/completions"]
    assert server.bodies[0]["logprobs"] is True
    assert server.bodies[0]["reasoning_effort"] == "none"


def test_a_base_url_that_ends_in_v1_is_not_extended() -> None:
    server = FakeServer({"A": -0.1, "B": -2.0})
    server.decider("custom", base_url="http://127.0.0.1:9000/v1").decide({}, CHOICE)

    assert server.paths == ["/v1/chat/completions"]


@pytest.mark.parametrize(
    ("runtime", "recorded"), [("ollama", OLLAMA_RESPONSE), ("vllm", OPENAI_RESPONSE)]
)
def test_real_response_formats_are_read(runtime: str, recorded: dict[str, Any]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/ps":
            loaded = {"name": "test:1b", "context_length": 8192}
            return httpx.Response(200, json={"models": [loaded]})
        return httpx.Response(200, json=recorded)

    decider = make_decider(
        {"runtime": runtime, "model": "test:1b", "prompt": "jev"},
        transport=httpx.MockTransport(handler),
    )

    assert decider.decide({}, CHOICE).fields["action"].value == "left"


def test_without_probabilities_two_equal_schema_answers_decide() -> None:
    server = FakeServer("no table", '{"answer": "A"}', '{"answer": "C"}')

    field = server.decider("lmstudio").decide({}, CHOICE).fields["action"]

    assert field.value == "left"
    assert field.confidence == pytest.approx((2 + 1 / 3) / 3)
    assert sum(field.probs.values()) == pytest.approx(1)
    schema = server.bodies[1]["response_format"]["json_schema"]["schema"]
    assert schema["properties"]["answer"]["enum"] == ["A", "B", "C"]


def test_an_answer_that_follows_the_position_gets_a_low_confidence() -> None:
    server = FakeServer("no table", *['{"answer": "A"}'] * 3)
    decider = server.decider("lmstudio")

    assert decider.decide({}, CHOICE).fields["action"].confidence < 0.6

    server.answers = ['{"answer": "B"}', '{"answer": "B"}']
    decider.decide({}, CHOICE)
    assert all("response_format" in body for body in server.bodies[-2:])


@pytest.mark.parametrize("count", [2, 3, 4])
def test_schema_answer_orders_are_unique(count: int) -> None:
    criteria = {f"value-{index}": str(index) for index in range(count - 1)}
    server = FakeServer("no table", *['{"answer": "A"}'] * 3)

    field = server.decider("lmstudio").decide(
        {}, {"field": Question(type="choice", criteria=criteria)}
    ).fields["field"]

    prompts = [body["messages"][1]["content"] for body in server.bodies[1:]]
    assert len(prompts) == len(set(prompts))
    if count == 2:
        assert list(field.probs.values()) == pytest.approx([0.5, 0.5])


def test_the_image_goes_only_to_models_that_can_see() -> None:
    image = Image.new("RGB", (4, 4))
    table = {"A": -0.1, "B": -2.0}
    server = FakeServer(table, table)

    server.decider(vision=True).decide({}, CHOICE, image=image)
    server.decider().decide({}, CHOICE, image=image)

    assert len(server.bodies[0]["messages"][1]["images"]) == 1
    assert "images" not in server.bodies[1]["messages"][1]


def test_unknown_abstain_returns_criteria_value() -> None:
    result = FakeServer({"A": -1.0, "B": -2.0, "C": -0.05}).decider().decide({}, CHOICE)

    assert result.fields["action"].value == "unknown"


def test_more_than_twenty_options_is_rejected_before_http() -> None:
    criteria = {f"value-{index}": str(index) for index in range(21)}

    with pytest.raises(ValueError, match="limit is 20 options plus unknown"):
        FakeServer().decider().decide({}, {"field": Question(type="choice", criteria=criteria)})


def test_twenty_options_plus_unknown_is_accepted() -> None:
    criteria = {f"value-{index}": str(index) for index in range(20)}
    questions = {"field": Question(type="choice", criteria=criteria)}

    decision = FakeServer({"A": -0.1, "U": -3.0}).decider().decide({}, questions)

    assert len(decision.fields["field"].probs) == 21


@pytest.mark.parametrize(("language", "temperature"), [("en", 1.0508), ("tr", 1.1628)])
def test_engine_applies_language_calibration(language: str, temperature: float) -> None:
    server = FakeServer({"A": -0.1, "B": -1.5, "C": -2.5})
    decider = server.decider(prompt="jev", calibration="builtin:deem-4b", language=language)

    decision = decider.decide({}, CHOICE)
    expected = rescale(softmax([-0.1, -1.5, -2.5]), temperature)

    assert decision.calibrated is True
    assert list(decision.fields["action"].probs.values()) == pytest.approx(expected)


def test_make_decider_rejects_settings_that_cannot_work() -> None:
    with pytest.raises(ModelError, match="has no address"):
        make_decider({"runtime": "other", "model": "test:1b"})
    with pytest.raises(ModelError, match="No model is configured"):
        make_decider({"runtime": "ollama", "model": None})
    with pytest.raises(ValueError, match="language must be"):
        make_decider({"runtime": "ollama", "model": "m", "language": "fr"})
