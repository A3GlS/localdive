import base64
import json
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from localdive import api
from localdive.a11y.types import Snapshot
from localdive.decide.types import Decision, FieldResult
from localdive.interfaces import BrainReply, Point, Shot


class FakeScreen:
    def capture(self, monitor: int | None = None) -> Shot:
        return Shot(Image.new("RGB", (2000, 1000), "white"), 1, (0, 0), 1.0)


class FakeGrounder:
    def locate(self, shot: Shot, target: str) -> Point:
        return Point(25, 50, note=target)


class FakeActuator:
    def __init__(self) -> None:
        self.events: list[tuple[Any, ...]] = []

    def click(self, x: int, y: int, button: str = "left", double: bool = False) -> None:
        self.events.append(("click", x, y, button, double))

    def type_text(self, text: str) -> None:
        self.events.append(("type", text))

    def press_keys(self, keys: list[str]) -> None:
        self.events.append(("keys", keys))

    def scroll(
        self,
        direction: str,
        amount: int = 5,
        x: int | None = None,
        y: int | None = None,
    ) -> None:
        self.events.append(("scroll", direction, amount, x, y))


class FakeBrain:
    vision = True

    def step(self, messages: list[dict], tools: list[dict]) -> BrainReply:
        return BrainReply(
            tool_calls=[
                {
                    "function": {
                        "name": "done",
                        "arguments": json.dumps({"summary": "Finished"}),
                    }
                }
            ]
        )


class FakeTTS:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def speak(self, text: str) -> None:
        self.spoken.append(text)

    def stop(self) -> None:
        pass


class FakeSTT:
    def transcribe(self, audio: np.ndarray, sample_rate: int) -> str:
        assert sample_rate == 16000
        return "hello"


def install_runtime(tmp_path: Path) -> FakeActuator:
    actuator = FakeActuator()
    runtime = api.Runtime(
        {"action_log": str(tmp_path / "actions.jsonl"), "planner": "llm"},
        screen=FakeScreen(),
        actuator=actuator,
        brain=FakeBrain(),
        grounder=FakeGrounder(),
        tts=FakeTTS(),
        stt=FakeSTT(),
        listener=lambda seconds: (np.zeros(16, dtype=np.float32), 16000),
    )
    api.use_runtime(runtime)
    return actuator


def test_screenshot_and_direct_actions(tmp_path: Path) -> None:
    actuator = install_runtime(tmp_path)

    captured = api.screenshot(max_side=1000)
    clicked = api.click(target="OK")
    typed = api.type_text("hello", target="Field", enter=True)
    listened = api.listen()
    spoken = api.say("Done")

    assert captured["ok"]
    assert (captured["width"], captured["height"]) == (1000, 500)
    assert base64.b64decode(captured["png_base64"]).startswith(b"\x89PNG")
    assert clicked == {
        "ok": True,
        "x": 25,
        "y": 50,
        "button": "left",
        "double": False,
    }
    assert typed["ok"]
    assert listened["text"] == "hello"
    assert spoken["ok"]
    assert actuator.events == [
        ("click", 25, 50, "left", False),
        ("click", 25, 50, "left", False),
        ("type", "hello"),
        ("keys", ["enter"]),
    ]


def test_missing_voice_names_the_source_extra(tmp_path: Path) -> None:
    install_runtime(tmp_path)
    runtime = api._get_runtime()
    runtime.overlay = None
    runtime.tts = None
    runtime.stt = None
    runtime.listener = None

    for result in (api.say("Done"), api.listen()):
        assert result == {
            "ok": False,
            "error": (
                "Voice support is missing. Install localdive[voice] from source: "
                "https://github.com/EschatiaLabs/localdive#install"
            ),
        }


def test_risky_action_is_refused_without_confirmation(tmp_path: Path) -> None:
    actuator = install_runtime(tmp_path)

    result = api.click(target="Send")

    assert not result["ok"]
    assert "refused" in result["error"]
    assert actuator.events == []


def test_run_task_and_status(tmp_path: Path) -> None:
    install_runtime(tmp_path)

    result = api.run_task("Finish")
    current = api.status()

    assert result["ok"]
    assert result["summary"] == "Finished"
    assert current["ok"]
    assert current["voice"]
    assert (tmp_path / "actions.jsonl").exists()


class FakeDecider:
    def decide(self, state: dict[str, object], questions: dict[str, Any]) -> Decision:
        field = next(iter(questions))
        value = "answer" if field == "intent" else "done"
        result = FieldResult(value, {value: 1.0}, 1.0)
        return Decision({field: result}, "fake", 0.0, False)


class FakeElements:
    def snapshot(self, max_elements: int = 200, timeout_s: float = 1.5) -> Snapshot:
        return Snapshot("TestApp", "Editor", (), "fake")


class ReplyBrain:
    vision = False

    def step(self, messages: list[dict], tools: list[dict]) -> BrainReply:
        return BrainReply(content="A short reply")


def test_run_task_uses_decider_by_default_and_routes_auto(tmp_path: Path) -> None:
    actuator = FakeActuator()
    runtime = api.Runtime(
        {"action_log": str(tmp_path / "actions.jsonl")},
        screen=FakeScreen(),
        actuator=actuator,
        brain=ReplyBrain(),
        grounder=FakeGrounder(),
        decider=FakeDecider(),
        elements=FakeElements(),
    )
    api.use_runtime(runtime)

    decided = api.run_task("Finish")
    routed = api.run_task("What is open?", mode="auto")

    assert decided["ok"]
    assert decided["summary"] == "Goal complete"
    assert routed["ok"]
    assert routed["summary"] == "A short reply"
    assert actuator.events == []


def test_decision_task_starts_without_a_brain(tmp_path: Path) -> None:
    runtime = api.Runtime(
        {"action_log": str(tmp_path / "actions.jsonl"), "decider": "custom:7b"},
        screen=FakeScreen(),
        actuator=FakeActuator(),
        grounder=FakeGrounder(),
        decider=FakeDecider(),
        elements=FakeElements(),
    )
    api.use_runtime(runtime)

    result = api.run_task("Finish")

    assert result["ok"]
    assert result["summary"] == "Goal complete"
    assert runtime.get_optional_brain() is None
