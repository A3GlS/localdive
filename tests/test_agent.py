import base64
import json
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from localdive.agent.loop import AgentLoop, parse_json_calls
from localdive.agent.tools import tool_names, tool_schemas
from localdive.events import EventBus
from localdive.interfaces import BrainReply, Point, Shot
from localdive.perception.screen import WindowInfo
from localdive.safety.killswitch import KillSwitch
from localdive.safety.policy import SafetyPolicy


def native(name: str, arguments: dict[str, Any]) -> BrainReply:
    return BrainReply(
        tool_calls=[
            {
                "id": "call-1",
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(arguments)},
            }
        ]
    )


class FakeBrain:
    def __init__(self, replies: list[BrainReply]) -> None:
        self.replies = iter(replies)
        self.calls: list[tuple[list[dict], list[dict]]] = []
        self.vision = True

    def step(self, messages: list[dict], tools: list[dict]) -> BrainReply:
        self.calls.append((messages, tools))
        return next(self.replies)


class FakeScreen:
    def __init__(self) -> None:
        self.captures = 0

    def capture(self, monitor: int | None = None) -> Shot:
        self.captures += 1
        return Shot(Image.new("RGB", (100, 100), "white"), 1, (0, 0), 1.0)


class FakeGrounder:
    def __init__(self, points: list[Point] | None = None) -> None:
        self.points = points
        self.targets: list[str] = []

    def locate(self, shot: Shot, target: str) -> Point:
        self.targets.append(target)
        if self.points is not None:
            return self.points.pop(0)
        return Point(10, 20, note=target)


class RecordingActuator:
    def __init__(self) -> None:
        self.events: list[tuple[Any, ...]] = []

    def move(self, x: int, y: int, glide: float = 0.0) -> None:
        self.events.append(("move", x, y))

    def click(self, x: int, y: int, button: str = "left", double: bool = False) -> None:
        self.events.append(("click", x, y, button, double))

    def double_click(self, x: int, y: int, button: str = "left") -> None:
        self.click(x, y, button, True)

    def right_click(self, x: int, y: int) -> None:
        self.click(x, y, "right")

    def drag(self, start: tuple[int, int], end: tuple[int, int]) -> None:
        self.events.append(("drag", start, end))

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


class FakeOverlay:
    def __init__(self, answers: list[bool] | None = None) -> None:
        self.answers = answers or []
        self.points: list[tuple[Point, str]] = []
        self.prompts: list[str] = []
        self.clears = 0

    def clear(self) -> None:
        self.clears += 1

    def show_point(self, point: Point, label: str = "") -> None:
        self.points.append((point, label))

    def ask_confirm(self, prompt: str) -> bool:
        self.prompts.append(prompt)
        return self.answers.pop(0) if self.answers else False


def make_loop(
    brain: FakeBrain,
    *,
    grounder: FakeGrounder | None = None,
    overlay: FakeOverlay | None = None,
    policy: SafetyPolicy | None = None,
    bus: EventBus | None = None,
    stop: KillSwitch | None = None,
    log_path: Path | None = None,
    max_side: int = 1280,
) -> tuple[AgentLoop, RecordingActuator, FakeScreen]:
    actuator = RecordingActuator()
    screen = FakeScreen()
    loop = AgentLoop(
        brain,
        screen,
        grounder or FakeGrounder(),
        actuator,
        overlay=overlay,
        policy=policy,
        bus=bus,
        stop=stop,
        sleep=lambda seconds: None,
        window_info=lambda: WindowInfo(title="Editor", app="TestApp"),
        log_path=log_path,
        max_side=max_side,
    )
    return loop, actuator, screen


def test_three_step_task_uses_one_capture_per_step(tmp_path: Path) -> None:
    brain = FakeBrain(
        [
            native("click", {"target": "OK"}),
            BrainReply(content='{"action":"type_text","arguments":{"text":"hello"}}'),
            native("done", {"summary": "Finished"}),
        ]
    )
    log_path = tmp_path / "actions.jsonl"
    loop, actuator, screen = make_loop(brain, log_path=log_path)

    result = loop.run("Test the app")

    assert result.ok
    assert result.steps == 3
    assert actuator.events == [("click", 10, 20, "left", False), ("type", "hello")]
    assert screen.captures == 3
    assert brain.calls[0][1] == tool_schemas("do")
    logged = log_path.read_text()
    assert "hello" not in logged
    assert "[text omitted]" in logged


def test_vision_brain_receives_downscaled_screenshot_on_every_step() -> None:
    brain = FakeBrain(
        [native("click", {"target": "OK"}), native("done", {"summary": "Finished"})]
    )
    loop, _, _ = make_loop(brain, max_side=40)

    result = loop.run("Test the app")

    assert result.ok
    assert len(brain.calls) == 2
    for messages, _ in brain.calls:
        content = messages[-1]["content"]
        assert isinstance(content, list)
        assert content[0]["type"] == "text"
        assert content[1]["type"] == "image_url"
        encoded = content[1]["image_url"]["url"].split(",", 1)[1]
        with Image.open(BytesIO(base64.b64decode(encoded))) as image:
            assert image.size == (40, 40)


def test_text_brain_receives_action_results_and_grounder_notes() -> None:
    brain = FakeBrain(
        [native("click", {"target": "OK"}), native("done", {"summary": "Finished"})]
    )
    brain.vision = False
    loop, _, _ = make_loop(brain)

    result = loop.run("Test the app")

    assert result.ok
    first = brain.calls[0][0][-1]["content"]
    second = brain.calls[1][0][-1]["content"]
    assert isinstance(first, str)
    assert isinstance(second, str)
    assert "Active window: TestApp Editor" in first
    assert "Recent actions:\nNo actions yet." in first
    assert "Recent actions:\nclick OK: done" in second
    assert "Grounder notes:\nOK: OK at (10, 20)" in second


def test_risky_action_denial_reaches_done_without_clicking() -> None:
    brain = FakeBrain(
        [
            native("click", {"target": "Send"}),
            native("done", {"summary": "Cancelled"}),
        ]
    )
    overlay = FakeOverlay([False])
    bus = EventBus()
    replies: list[bool] = []
    bus.on("confirm_reply", lambda **data: replies.append(data["approved"]))
    loop, actuator, _ = make_loop(brain, overlay=overlay, bus=bus)

    result = loop.run("Reply to the message")

    assert result.ok
    assert actuator.events == []
    assert replies == [False]
    assert "Allow click?" in overlay.prompts[0]


def test_stop_event_mid_task() -> None:
    brain = FakeBrain(
        [native("click", {"target": "OK"}), native("done", {"summary": "Late"})]
    )
    bus = EventBus()
    stop = KillSwitch()
    loop, actuator, _ = make_loop(brain, bus=bus, stop=stop)
    bus.on(
        "action",
        lambda **data: bus.emit("stop", source="test")
        if data["status"] == "planned"
        else None,
    )

    result = loop.run("Stop safely")

    assert not result.ok
    assert result.summary == "Task stopped"
    assert result.steps == 1
    assert len(actuator.events) == 1


@pytest.mark.parametrize("target", ["", "   ", None])
def test_click_requires_a_target_before_grounding(target: str | None) -> None:
    brain = FakeBrain([native("click", {"target": target}), native("done", {"summary": "Stopped"})])
    bus = EventBus()
    errors: list[str] = []
    bus.on("error", lambda **data: errors.append(data["error"]))
    brain.vision = False
    grounder = FakeGrounder()
    loop, actuator, _ = make_loop(brain, grounder=grounder, bus=bus)

    loop.run("Click Send")

    assert len(errors) == 1
    assert "target" in errors[0]
    retry_messages, _ = brain.calls[1]
    assert errors[0] in retry_messages[-1]["content"]
    assert grounder.targets == []
    assert actuator.events == []


def test_confirmed_click_uses_grounded_target() -> None:
    brain = FakeBrain([native("click", {"target": "Send"}), native("done", {"summary": "Sent"})])
    grounder = FakeGrounder([Point(30, 40)])
    loop, actuator, _ = make_loop(brain, grounder=grounder, overlay=FakeOverlay([True]))

    assert loop.run("Click Send").ok
    assert grounder.targets == ["Send"]
    assert actuator.events == [("click", 30, 40, "left", False)]


def test_not_found_recovery() -> None:
    brain = FakeBrain(
        [
            native("click", {"target": "Missing"}),
            native("click", {"target": "OK"}),
            native("done", {"summary": "Recovered"}),
        ]
    )
    grounder = FakeGrounder([Point(0, 0, found=False), Point(30, 40)])
    loop, actuator, _ = make_loop(brain, grounder=grounder)

    result = loop.run("Find the right button")

    assert result.ok
    assert actuator.events == [("click", 30, 40, "left", False)]


def test_malformed_json_recovery() -> None:
    brain = FakeBrain(
        [BrainReply(content="I cannot format this"), native("done", {"summary": "Recovered"})]
    )
    bus = EventBus()
    errors: list[str] = []
    bus.on("error", lambda **data: errors.append(data["error"]))
    loop, _, _ = make_loop(brain, bus=bus)

    result = loop.run("Recover")

    assert result.ok
    assert result.steps == 2
    assert len(errors) == 1
    assert "valid action" in errors[0]


def test_dry_run_draws_without_acting() -> None:
    brain = FakeBrain(
        [native("click", {"target": "OK"}), native("done", {"summary": "Previewed"})]
    )
    overlay = FakeOverlay()
    loop, actuator, _ = make_loop(brain, overlay=overlay, policy=SafetyPolicy(dry_run=True))

    result = loop.run("Preview a click")

    assert result.ok
    assert actuator.events == []
    assert overlay.points[0][1] == "Would click"


def test_show_me_registry_and_json_fallback() -> None:
    schemas = tool_schemas("show")
    names = tool_names("show")

    assert names == {"point", "wait", "say", "ask_user", "done", "fail"}
    assert "click" not in names
    schemas[0]["function"]["name"] = "changed"
    assert tool_schemas("show")[0]["function"]["name"] == "point"

    calls = parse_json_calls(
        '```json\n{"action":"point","target":"Save","note":"Here"}\n```'
    )
    assert calls[0].name == "point"
    assert calls[0].arguments == {"target": "Save", "note": "Here"}
