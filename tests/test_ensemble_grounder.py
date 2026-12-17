"""Tests for multi-model EnsembleGrounder (fallback, parallel consensus, visual A/B referee)."""

from __future__ import annotations

import threading
from typing import Any

import pytest
from PIL import Image

from localdive.api import Runtime
from localdive.grounding.ensemble import EnsembleGrounder
from localdive.interfaces import BrainReply, ModelError, Point, Shot


def _shot(size: tuple[int, int] = (400, 300)) -> Shot:
    return Shot(Image.new("RGB", size, (240, 240, 240)), monitor=1, origin=(0, 0), scale=1.0)


class StubGrounder:
    def __init__(self, result: Point | Exception, *, barrier: threading.Barrier | None = None):
        self.result = result
        self.barrier = barrier
        self.calls = 0

    def locate(self, shot: Shot, target: str, window: Any = None) -> Point:
        self.calls += 1
        if self.barrier is not None:
            self.barrier.wait(timeout=2)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


class StubReferee:
    def __init__(self, reply: str, *, vision: bool = True) -> None:
        self.reply = reply
        self.vision = vision
        self.calls = 0
        self.prompts: list[str] = []

    def step(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        *,
        schema: dict[str, Any] | None = None,
        max_tokens: int | None = None,
    ) -> BrainReply:
        self.calls += 1
        for part in messages[0]["content"]:
            if part.get("type") == "text":
                self.prompts.append(part["text"])
        return BrainReply(content=self.reply)


def test_fallback_mode_skips_advisor_when_primary_finds_target() -> None:
    primary = StubGrounder(Point(100, 120, found=True))
    advisor = StubGrounder(Point(200, 220, found=True))
    ensemble = EnsembleGrounder(primary, advisor, mode="fallback")

    result = ensemble.locate(_shot(), "Submit")

    assert result == Point(100, 120, found=True)
    assert primary.calls == 1
    assert advisor.calls == 0


def test_fallback_mode_uses_advisor_on_miss_or_error() -> None:
    miss = StubGrounder(Point(0, 0, found=False))
    advisor = StubGrounder(Point(240, 180, found=True))
    ensemble = EnsembleGrounder(miss, advisor, mode="fallback")
    assert ensemble.locate(_shot(), "Settings") == Point(240, 180, found=True)

    failing = StubGrounder(ModelError("local timeout", "timeout"))
    ensemble_err = EnsembleGrounder(failing, advisor, mode="fallback")
    assert ensemble_err.locate(_shot(), "Settings") == Point(240, 180, found=True)


def test_parallel_mode_runs_both_models_concurrently_and_uses_primary_on_consensus() -> None:
    # Barrier proves both grounders actually execute concurrently rather than sequentially.
    gate = threading.Barrier(2)
    primary = StubGrounder(Point(150, 120, found=True), barrier=gate)
    advisor = StubGrounder(Point(168, 130, found=True), barrier=gate)
    referee = StubReferee('{"choice": "B"}')
    ensemble = EnsembleGrounder(primary, advisor, mode="parallel", agree_px=40.0, referee=referee)

    result = ensemble.locate(_shot(), "Save")

    assert result == Point(150, 120, found=True)
    assert primary.calls == 1
    assert advisor.calls == 1
    assert referee.calls == 0


def test_parallel_mode_arbitrates_disagreement_with_visual_ab_referee() -> None:
    primary = StubGrounder(Point(80, 90, found=True))
    advisor = StubGrounder(Point(310, 220, found=True))

    ref_b = StubReferee('{"choice": "B"}')
    res_b = EnsembleGrounder(
        primary, advisor, mode="parallel", agree_px=32.0, referee=ref_b
    ).locate(_shot(), "VS Code")
    assert res_b == Point(310, 220, found=True)
    assert ref_b.calls == 1
    assert "VS Code" in ref_b.prompts[0]

    ref_a = StubReferee('{"choice": "A"}')
    res_a = EnsembleGrounder(
        primary, advisor, mode="parallel", agree_px=32.0, referee=ref_a
    ).locate(_shot(), "VS Code")
    assert res_a == Point(80, 90, found=True)

    ref_none = StubReferee('{"choice": "neither"}')
    res_none = EnsembleGrounder(
        primary, advisor, mode="parallel", agree_px=32.0, referee=ref_none
    ).locate(_shot(), "VS Code")
    assert res_none.found is False


def test_parallel_mode_recovers_when_one_model_errors_or_misses() -> None:
    failing = StubGrounder(ModelError("remote unreachable", "unreachable"))
    primary = StubGrounder(Point(110, 140, found=True))
    res = EnsembleGrounder(primary, failing, mode="parallel").locate(_shot(), "Close")
    assert res == Point(110, 140, found=True)


def test_runtime_wires_ensemble_grounder_reusing_brain_when_advisor_omits_model() -> None:
    runtime = Runtime(
        {
            "brain": {
                "runtime": "openai",
                "base_url": "https://api.example.test/v1",
                "model": "vision-big",
                "vision": True,
            },
            "eyes": {
                "runtime": "ollama",
                "model": "mertkayacs/deixis-4b:q4_k_m",
                "adapter": "deixis",
                "advisor": {
                    "mode": "parallel",
                    "agree_px": 48,
                },
            },
        }
    )
    grounder = runtime.get_grounder()
    assert isinstance(grounder, EnsembleGrounder)
    assert grounder.mode == "parallel"
    assert grounder.agree_px == 48.0
    assert grounder.advisor.brain.model == "vision-big"
    assert grounder.referee is not None


def test_ensemble_rejects_invalid_mode() -> None:
    g = StubGrounder(Point(0, 0, found=False))
    with pytest.raises(ValueError, match="Unknown advisor mode"):
        EnsembleGrounder(g, g, mode="bogus")  # type: ignore[arg-type]
