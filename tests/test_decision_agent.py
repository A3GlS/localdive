from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PIL import Image

from localdive.a11y.types import Element, Snapshot
from localdive.agent.decision import DecisionLoop
from localdive.agent.executor import StepResult
from localdive.decide.types import Decision, FieldResult
from localdive.events import EventBus
from localdive.interfaces import BrainReply, Point, Shot
from localdive.perception.windows import Window
from localdive.safety.killswitch import KillSwitch
from localdive.safety.policy import SafetyPolicy


class FakeDecider:
    def __init__(
        self,
        choices: list[str] | Callable[[dict[str, object], dict[str, str]], str],
        confidence: float = 0.95,
    ) -> None:
        self.choices = choices
        self.confidence = confidence
        self.calls: list[tuple[dict[str, object], dict[str, str]]] = []
        self.images: list[Image.Image | None] = []
        self.probs: dict[str, float] | None = None

    def decide(
        self,
        state: dict[str, object],
        questions: dict[str, Any],
        *,
        image: Image.Image | None = None,
    ) -> Decision:
        field = next(iter(questions))
        criteria = questions[field].criteria
        assert isinstance(criteria, dict)
        self.calls.append((state, dict(criteria)))
        self.images.append(image)
        chosen = self.choices(state, criteria) if callable(self.choices) else self.choices.pop(0)
        probs = {value: 0.0 for value in criteria}
        probs.update(self.probs or {chosen: self.confidence, "unknown": 1 - self.confidence})
        result = FieldResult(chosen, probs, self.confidence)
        return Decision({field: result}, "fake", 0.001, False)


class FakeElements:
    def __init__(self, snapshot: Snapshot) -> None:
        self.current = snapshot

    def snapshot(self, max_elements: int = 200, timeout_s: float = 1.5) -> Snapshot:
        return self.current


class FakeScreen:
    def capture(self, monitor: int | None = None) -> Shot:
        return Shot(Image.new("RGB", (100, 100), "white"), 1, (0, 0), 1.0)


class FakeGrounder:
    def __init__(self, point: Point | None = None) -> None:
        self.point = point or Point(40, 50)
        self.targets: list[str] = []
        self.windows: list[Window | None] = []

    def locate(self, shot: Shot, target: str, window: Window | None = None) -> Point:
        self.targets.append(target)
        self.windows.append(window)
        return self.point


class FakeWindows:
    def target(self) -> Window | None:
        return Window(7, title="Editor", app="TestApp", box=(0, 0, 400, 300))


class RecordingActuator:
    def __init__(self) -> None:
        self.events: list[tuple[Any, ...]] = []
        self.on_click: Callable[[], None] | None = None
        self.on_type: Callable[[str], None] | None = None

    def click(self, x: int, y: int, button: str = "left", double: bool = False) -> None:
        self.events.append(("click", x, y, button, double))
        if self.on_click is not None:
            self.on_click()

    def type_text(self, text: str) -> None:
        self.events.append(("type", text))
        if self.on_type is not None:
            self.on_type(text)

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
    def __init__(self) -> None:
        self.points: list[tuple[Point, str]] = []
        self.statuses: list[str] = []
        self.clears = 0

    def clear(self) -> None:
        self.clears += 1

    def show_point(self, point: Point, label: str = "") -> None:
        self.points.append((point, label))

    def set_status(self, status: str) -> None:
        self.statuses.append(status)


class FakeBrain:
    def __init__(self, replies: list[str], vision: bool = False) -> None:
        self.replies = iter(replies)
        self.vision = vision
        self.calls: list[tuple[list[dict], list[dict], dict[str, Any]]] = []

    def step(self, messages: list[dict], tools: list[dict], **kwargs: Any) -> BrainReply:
        self.calls.append((messages, tools, kwargs))
        return BrainReply(content=next(self.replies))


class FakeTTS:
    def __init__(self) -> None:
        self.spoken: list[str] = []

    def speak(self, text: str) -> None:
        self.spoken.append(text)


def snapshot_with(element: Element, *, source: str = "fake") -> Snapshot:
    return Snapshot("TestApp", "Settings", (element,), source)


def make_loop(
    source: FakeElements,
    choices: list[str] | Callable[[dict[str, object], dict[str, str]], str],
    *,
    confidence: float = 0.95,
    brain: FakeBrain | None = None,
    grounder: FakeGrounder | None = None,
    overlay: FakeOverlay | None = None,
    confirm: Callable[[str], bool] | None = None,
    tts: FakeTTS | None = None,
    bus: EventBus | None = None,
    policy: SafetyPolicy | None = None,
    log_path: Path | None = None,
) -> tuple[DecisionLoop, RecordingActuator, FakeDecider]:
    decider = FakeDecider(choices, confidence)
    actuator = RecordingActuator()
    loop = DecisionLoop(
        decider=decider,
        elements=source,
        screen=FakeScreen(),
        grounder=grounder or FakeGrounder(),
        actuator=actuator,
        brain=brain,
        overlay=overlay,
        confirm=confirm,
        tts=tts,
        bus=bus,
        policy=policy,
        sleep=lambda seconds: None,
        log_path=log_path,
        windows=FakeWindows(),
    )
    return loop, actuator, decider


def test_dark_mode_switch_uses_accessibility_element() -> None:
    switch = Element(0, "switch", "Dark mode", None, (10, 10, 10, 20), checked=False)
    source = FakeElements(snapshot_with(switch))
    loop, actuator, decider = make_loop(source, ["e0", "done"])

    def clicked() -> None:
        source.current = snapshot_with(
            Element(0, "switch", "Dark mode", None, switch.box, checked=True)
        )

    actuator.on_click = clicked
    result = loop.run("Turn on dark mode")

    assert result.ok
    assert actuator.events == [("click", 15, 20, "left", False)]
    assert decider.calls[0][1]["e0"] == 'turn on switch "Dark mode"'
    assert decider.calls[1][1]["e0"] == 'turn off switch "Dark mode"'
    assert decider.calls[0][0]["step"] == "1 of 25"
    assert decider.images[0] is not None


def test_accessibility_click_publishes_point_before_input() -> None:
    button = Element(0, "button", "Compose", None, (10, 20, 30, 40))
    source = FakeElements(snapshot_with(button))
    bus = EventBus()
    order: list[str] = []
    bus.on("point", lambda **data: order.append("point"))
    loop, actuator, _ = make_loop(source, ["e0", "done"], bus=bus)
    actuator.on_click = lambda: order.append("click")

    result = loop.run("Click Compose")

    assert result.ok
    assert order[:2] == ["point", "click"]


def test_todo_text_is_typed_once_then_enter_then_done() -> None:
    field = Element(0, "textbox", "New task", "", (10, 10, 100, 20), focused=True)
    source = FakeElements(snapshot_with(field))
    brain = FakeBrain([])

    def choose(state: dict[str, object], options: dict[str, str]) -> str:
        for value, text in options.items():
            if text.startswith('type "'):
                return value
        if "press enter" in str(state["history"]):
            return "done"
        return "enter"

    loop, actuator, decider = make_loop(
        source,
        choose,
        brain=brain,
        policy=SafetyPolicy(yolo=True),
    )

    def typed(text: str) -> None:
        source.current = snapshot_with(
            Element(0, "textbox", "New task", text, field.box, focused=True)
        )

    actuator.on_type = typed
    result = loop.run('Add a todo "Buy milk"')

    assert result.ok
    assert [event for event in actuator.events if event[0] == "type"] == [("type", "Buy milk")]
    assert actuator.events[-1] == ("keys", ["enter"])
    assert source.current.elements[0].value == "Buy milk"
    assert decider.calls[0][1]["e0"] == 'type "Buy milk" into textbox "New task"'
    assert decider.calls[1][1]["e0"] == 'click into textbox "New task"'
    assert "type" not in decider.calls[1][1]
    assert brain.calls == []


def test_low_confidence_asks_and_no_stops() -> None:
    source = FakeElements(snapshot_with(Element(0, "button", "Save", None, (0, 0, 10, 10))))
    prompts: list[str] = []

    def deny(prompt: str) -> bool:
        prompts.append(prompt)
        return False

    loop, actuator, _ = make_loop(source, ["e0"], confidence=0.48, confirm=deny)
    result = loop.run("Save the document")

    assert not result.ok
    assert actuator.events == []
    assert prompts == ['Should I click button "Save"?']


def test_low_confidence_without_confirmer_lists_top_three_options() -> None:
    source = FakeElements(snapshot_with(Element(0, "button", "Save", None, (0, 0, 10, 10))))
    loop, actuator, decider = make_loop(source, ["e0"], confidence=0.48)
    decider.probs = {"e0": 0.48, "enter": 0.3, "done": 0.12}

    result = loop.run("Save the document")

    assert not result.ok
    assert actuator.events == []
    assert 'click button "Save" (48%)' in result.summary
    assert "press enter (30%)" in result.summary
    assert "the goal is complete (12%)" in result.summary


def test_empty_snapshot_uses_deixis_eyes() -> None:
    source = FakeElements(Snapshot("TestApp", "Canvas", (), "none"))
    grounder = FakeGrounder(Point(40, 50))
    loop, actuator, _ = make_loop(source, ["eyes", "done"], grounder=grounder)

    result = loop.run("Click the blue circle")

    assert result.ok
    assert grounder.targets == ["Click the blue circle"]
    assert [window.id for window in grounder.windows if window] == [7]
    assert actuator.events == [("click", 40, 50, "left", False)]


def test_deixis_click_uses_goal_in_safety_policy() -> None:
    source = FakeElements(Snapshot("TestApp", "Canvas", (), "none"))
    prompts: list[str] = []

    def deny(prompt: str) -> bool:
        prompts.append(prompt)
        return False

    loop, actuator, _ = make_loop(source, ["eyes"], confirm=deny)
    result = loop.run("Click Send")

    assert not result.ok
    assert actuator.events == []
    assert len(prompts) == 1
    assert "Allow click?" in prompts[0]


def test_missing_deixis_point_drops_eyes_on_the_next_step() -> None:
    source = FakeElements(Snapshot("TestApp", "Canvas", (), "none"))
    grounder = FakeGrounder(Point(0, 0, found=False))
    loop, actuator, decider = make_loop(source, ["eyes", "done"], grounder=grounder)

    result = loop.run("Click the missing circle")

    assert result.ok
    assert actuator.events == []
    assert "eyes" not in decider.calls[1][1]
    assert "not found" in decider.calls[1][0]["history"]


def test_show_mode_points_without_sending_input() -> None:
    button = Element(0, "button", "Appearance", None, (10, 20, 30, 40))
    source = FakeElements(snapshot_with(button))
    overlay = FakeOverlay()
    loop, actuator, _ = make_loop(source, ["e0", "done"], overlay=overlay)

    result = loop.run("Show me Appearance", mode="show")

    assert result.ok
    assert actuator.events == []
    assert overlay.points[0][0].box == button.box
    assert overlay.points[0][1] == 'Click "Appearance"'


def test_router_answer_uses_brain_and_no_actuator() -> None:
    source = FakeElements(snapshot_with(Element(0, "button", "Settings", None, (10, 20, 30, 40))))
    brain = FakeBrain(["Settings is open."])
    tts = FakeTTS()
    bus = EventBus()
    transcripts: list[str] = []
    bus.on("transcript", lambda **data: transcripts.append(data["text"]))
    loop, actuator, decider = make_loop(
        source,
        ["answer"],
        brain=brain,
        tts=tts,
        bus=bus,
    )

    result = loop.run("What is open?", mode="auto")

    assert result.ok
    assert result.summary == "Settings is open."
    assert actuator.events == []
    assert decider.calls[0][0]["request"] == "What is open?"
    assert "Settings" in brain.calls[0][0][-1]["content"]
    assert transcripts == ["Settings is open."]
    assert tts.spoken == ["Settings is open."]


def test_unquoted_text_is_requested_once_with_deterministic_limits() -> None:
    field = Element(0, "textbox", "New task", "", (10, 10, 100, 20), focused=True)
    source = FakeElements(snapshot_with(field))
    brain = FakeBrain(["Buy milk"])
    loop, _, _ = make_loop(source, ["done"], brain=brain)

    result = loop.run("Add Buy milk as a todo")

    assert result.ok
    assert len(brain.calls) == 1
    assert brain.calls[0][2] == {"temperature": 0, "max_tokens": 40}


def test_no_brain_router_omits_answer_and_text_stays_empty() -> None:
    field = Element(0, "textbox", "New task", "", (10, 10, 100, 20), focused=True)
    source = FakeElements(snapshot_with(field))
    loop, actuator, decider = make_loop(
        source,
        ["ask", "done"],
        brain=None,
        confirm=lambda prompt: True,
    )

    routed = loop.run("What is open?", mode="auto")
    decided = loop.run("Type hello")

    assert (routed.ok, routed.code) == (False, "needs_user")
    assert "other words" in routed.summary
    assert decided.ok
    assert set(decider.calls[0][1]) == {"act", "show", "ask"}
    assert decider.calls[1][0]["text_to_type"] == ""
    assert actuator.events == []


def test_three_unchanged_steps_stop_the_run() -> None:
    source = FakeElements(snapshot_with(Element(0, "button", "Appearance", None, (10, 20, 30, 40))))
    loop, _, _ = make_loop(source, ["wait", "wait", "wait"])

    result = loop.run("Wait for a change", max_steps=5)

    assert not result.ok
    assert result.steps == 3
    assert "without change" in result.summary


def test_stop_discards_a_late_decision() -> None:
    returned = threading.Event()
    release = threading.Event()

    class BlockingDecider:
        def decide(self, state: dict, questions: dict[str, Any], **options: Any) -> Decision:
            release.wait(1)
            returned.set()
            result = FieldResult("done", {"done": 1.0}, 1.0)
            return Decision({next(iter(questions)): result}, "fake", 0.0, False)

    source = FakeElements(snapshot_with(Element(0, "button", "Save", None, (0, 0, 10, 10))))
    loop, _, _ = make_loop(source, ["done"])
    switch = KillSwitch()
    loop.stop = switch
    loop.decider = BlockingDecider()
    threading.Timer(0.05, switch.stop).start()

    result = loop.run("Get the document ready")

    assert (result.ok, result.code) == (False, "stopped")
    assert not returned.is_set()
    release.set()


def test_pause_during_completion_never_repeats_the_action() -> None:
    switch = KillSwitch()

    class PausingDecider:
        completion_calls = 0

        def decide(
            self, state: dict, questions: dict[str, Any], **options: Any
        ) -> Decision:
            field = next(iter(questions))
            if field == "action":
                result = FieldResult("e0", {"e0": 1.0}, 1.0)
            else:
                self.completion_calls += 1
                if self.completion_calls == 1:
                    switch.pause()
                    threading.Timer(0.05, switch.resume).start()
                result = FieldResult("yes", {"yes": 1.0}, 1.0)
            return Decision({field: result}, "fake", 0.0, False)

    class ProvenExecutor:
        step = 0
        calls = 0

        def run(self, command: object) -> StepResult:
            self.calls += 1
            return StepResult(True, "Clicked Save.", changed=True)

    source = FakeElements(snapshot_with(Element(0, "button", "Save", None, (0, 0, 10, 10))))
    loop, _, _ = make_loop(source, ["e0"])
    executor = ProvenExecutor()
    loop.stop = switch
    loop.decider = PausingDecider()
    loop.executor = executor  # type: ignore[assignment]

    result = loop.run("Save the document")

    assert result.ok
    assert executor.calls == 1
    assert loop.decider.completion_calls == 2  # type: ignore[attr-defined]
