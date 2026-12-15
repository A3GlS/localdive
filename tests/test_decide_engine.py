from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
from typing import Literal, cast

import httpx
import pytest

from localdive.decide import JevDecider, make_decider
from localdive.decide.calibrate import rescale
from localdive.decide.readout import softmax
from localdive.decide.types import Question

FIXTURES = Path(__file__).parent / "fixtures" / "decide"
OLLAMA_RESPONSE = json.loads((FIXTURES / "ollama_generate.json").read_text(encoding="utf-8"))
OPENAI_RESPONSE = json.loads((FIXTURES / "openai_completions.json").read_text(encoding="utf-8"))


def _ollama_payload(table: dict[str, float]) -> dict[str, object]:
    payload = deepcopy(OLLAMA_RESPONSE)
    rows = cast("list[dict[str, object]]", payload["logprobs"])
    selected = max(table, key=table.__getitem__)
    rows[0]["token"] = selected
    rows[0]["logprob"] = table[selected]
    rows[0]["top_logprobs"] = [
        {"token": token, "logprob": logprob} for token, logprob in table.items()
    ]
    return payload


def _choice_questions() -> dict[str, Question]:
    return {"action": Question(type="choice", criteria={"left": "Left", "right": "Right"})}


def test_ollama_multi_field_substitution_and_request_body() -> None:
    bodies: list[dict[str, object]] = []
    urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        urls.append(str(request.url))
        if len(bodies) == 1:
            return httpx.Response(200, json=OLLAMA_RESPONSE)
        return httpx.Response(200, json=_ollama_payload({"A": -1.5, "B": -0.05}))

    decider = JevDecider(
        runtime="ollama",
        model="decision-test",
        transport=httpx.MockTransport(handler),
    )
    decision = decider.decide(
        {"window": "Editor"},
        {
            "action": Question(type="choice", criteria={"click": "Click it", "answer": "Answer"}),
            "confirm": Question(type="noul"),
        },
    )

    assert [field.value for field in decision.fields.values()] == ["click", "yes"]
    assert set(decision.fields["action"].probs) == {"click", "answer", "unknown"}
    assert decision.fields["confirm"].confidence == max(decision.fields["confirm"].probs.values())
    assert decision.model == "decision-test"
    assert decision.latency_s >= 0
    assert decision.calibrated is False
    assert urls == ["http://127.0.0.1:11434/api/generate"] * 2

    first, second = bodies
    assert first["raw"] is True
    assert first["stream"] is False
    assert first["logprobs"] is True
    assert first["top_logprobs"] == 20
    assert first["options"] == {"num_predict": 1, "temperature": 0, "seed": 0}
    assert first["keep_alive"] == "10m"
    assert first["prompt"].endswith('"action": "')
    assert "<decision>" not in first["prompt"]
    assert '"action": "A"' in second["prompt"]
    assert second["prompt"].endswith('"confirm": "')
    assert "<decision>" not in second["prompt"]


def test_unknown_abstain_returns_criteria_value() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        payload = _ollama_payload({"A": -1.0, "B": -2.0, "C": -0.05})
        return httpx.Response(200, json=payload)

    decider = JevDecider(
        runtime="ollama", model="decision-test", transport=httpx.MockTransport(handler)
    )

    result = decider.decide({}, _choice_questions()).fields["action"]

    assert result.value == "unknown"
    assert result.confidence == result.probs["unknown"]


def test_openai_completions_request_and_response() -> None:
    bodies: list[dict[str, object]] = []
    urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(json.loads(request.content))
        urls.append(str(request.url))
        return httpx.Response(200, json=OPENAI_RESPONSE)

    decider = JevDecider(
        runtime="openai",
        model="decision-test",
        base_url="http://127.0.0.1:8000/",
        transport=httpx.MockTransport(handler),
    )

    decision = decider.decide({}, _choice_questions())

    assert decision.fields["action"].value == "left"
    assert urls == ["http://127.0.0.1:8000/v1/completions"]
    body = bodies[0]
    assert body["model"] == "decision-test"
    assert body["max_tokens"] == 1
    assert body["temperature"] == 0
    assert body["seed"] == 0
    assert body["logprobs"] == 20
    assert "raw" not in body
    assert "options" not in body


@pytest.mark.parametrize(
    ("runtime", "base_url", "payload"),
    [
        ("ollama", None, {"model": "decision-test", "response": "", "done": True}),
        (
            "openai",
            "http://127.0.0.1:8000",
            {"choices": [{"text": "", "logprobs": None}]},
        ),
    ],
)
def test_missing_logprobs_has_clear_runtime_error(
    runtime: Literal["ollama", "openai"], base_url: str | None, payload: dict[str, object]
) -> None:
    transport = httpx.MockTransport(lambda _request: httpx.Response(200, json=payload))
    decider = JevDecider(
        runtime=runtime,
        model="decision-test",
        base_url=base_url,
        transport=transport,
    )

    with pytest.raises(RuntimeError, match=f"{runtime}.*logprobs are required") as error:
        decider.decide({}, _choice_questions())
    if runtime == "ollama":
        assert "Ollama 0.12.11 or newer" in str(error.value)


def test_more_than_twenty_options_is_rejected_before_http() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        raise AssertionError("HTTP must not be called")

    decider = JevDecider(
        runtime="ollama", model="decision-test", transport=httpx.MockTransport(handler)
    )
    questions = {
        "field": Question(
            type="choice", criteria={f"value-{index}": str(index) for index in range(21)}
        )
    }

    with pytest.raises(ValueError, match="limit is 20 options plus unknown"):
        decider.decide({}, questions)


def test_twenty_options_plus_unknown_is_accepted() -> None:
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=OLLAMA_RESPONSE)

    decider = JevDecider(
        runtime="ollama", model="decision-test", transport=httpx.MockTransport(handler)
    )
    questions = {
        "field": Question(
            type="choice", criteria={f"value-{index}": str(index) for index in range(20)}
        )
    }

    decision = decider.decide({}, questions)

    assert calls == 1
    assert len(decision.fields["field"].probs) == 21
    assert "unknown" in decision.fields["field"].probs


@pytest.mark.parametrize(("language", "temperature"), [("en", 1.0508), ("tr", 1.1628)])
def test_engine_applies_language_calibration(
    language: Literal["en", "tr"], temperature: float
) -> None:
    transport = httpx.MockTransport(lambda _request: httpx.Response(200, json=OLLAMA_RESPONSE))
    decider = JevDecider(
        runtime="ollama",
        model="decision-test",
        calibration="builtin:deem-4b",
        language=language,
        transport=transport,
    )

    decision = decider.decide({}, _choice_questions())
    expected = rescale(softmax([-0.1, -1.5, -2.5]), temperature)

    assert decision.calibrated is True
    assert decision.fields["action"].value == "left"
    assert list(decision.fields["action"].probs.values()) == pytest.approx(expected)
    assert decision.fields["action"].confidence == pytest.approx(expected[0])


def test_make_decider_factory() -> None:
    decider = make_decider(
        {"runtime": "ollama", "model": "decision-test", "timeout_s": 12, "language": "tr"}
    )

    assert isinstance(decider, JevDecider)
    assert decider.timeout_s == 12
    assert decider.language == "tr"
    with pytest.raises(ValueError, match="base_url is required"):
        make_decider({"runtime": "openai", "model": "decision-test"})
    with pytest.raises(ValueError, match="runtime must be"):
        make_decider({"runtime": "other", "model": "decision-test"})
