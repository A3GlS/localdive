from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from fake_desktop import Clock, Desktop, Pane
from localdive.a11y.types import Element, Snapshot
from localdive.agent.commands import Command
from localdive.agent.decision import ActionOption, DecisionLoop, build_options
from localdive.agent.executor import Executor, StepResult
from localdive.agent.scope import ScopedWindows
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


def test_unsure_decider_shares_its_choices_with_the_language_model() -> None:
    """The M81 probe on an Intel Mac: the decider chose the vision choice at 59 %, and the
    language model, which cannot see and knew nothing of that, picked a window button with 5 %.
    """
    shares = {"eyes": 0.59, "wait": 0.14, "enter": 0.08, "e1": 0.06, "e2": 0.05}

    class PrefersVision(FakeDecider):
        def decide(
            self, state: dict[str, object], questions: dict[str, Any], *, image: Any = None
        ) -> Decision:
            field = next(iter(questions))
            if field == "goal_complete":
                result = FieldResult("yes", {"yes": 1.0, "no": 0.0}, 1.0)
            else:
                result = FieldResult("eyes", shares, shares["eyes"])
            return Decision({field: result}, "fake", 0.0, False)

    class ProvenExecutor:
        step = 0
        commands: list[Command] = []

        def run(self, command: Command) -> StepResult:
            self.commands.append(command)
            return StepResult(True, "Clicked settings.", changed=True)

    buttons = (
        Element(1, "button", "close button", None, (128, 128, 16, 16)),
        Element(
            2,
            "button",
            "this button also has an action to zoom the window",
            None,
            (174, 128, 16, 16),
        ),
    )
    answer = '{"action": "click", "target": "this button also has an action to zoom the window"}'
    brain = FakeBrain(["NONE", answer])
    loop, _, _ = make_loop(FakeElements(Snapshot("Python", "Probe Notes", buttons, "ax")), ["eyes"])
    executor = ProvenExecutor()
    loop.brain = brain
    loop.decider = PrefersVision(["eyes"], shares["eyes"])
    loop.executor = executor  # type: ignore[assignment]

    loop.run("find the settings button and click it")

    prompt = brain.calls[-1][0][1]["content"]
    assert prompt.endswith(
        "Visible choices, with the share of the decision model:\n"
        "- click what the vision model points to for the goal (59%)\n"
        "- wait for the screen to update (14%)\n"
        "- press enter (8%)\n"
        '- click button "close button" (6%)\n'
        '- click button "this button also has an action to zoom the window" (5%)\n'
        "- scroll down (0%)\n"
        "- scroll up (0%)\n"
        "- ask the user a question first (0%)"
    )


def test_vision_choice_when_only_the_window_buttons_are_accessible() -> None:
    """The M81 probe on macOS: a Tk window shows its three window buttons and nothing else.

    Each of them scored as related to a goal with the word "button" in it, so the vision choice
    was missing and nothing could reach the Settings button of the window.
    """
    buttons = (
        Element(1, "button", "close button", None, (128, 128, 16, 16)),
        Element(
            2,
            "button",
            "this button also has an action to zoom the window",
            None,
            (174, 128, 16, 16),
        ),
        Element(3, "button", "minimize button", None, (151, 128, 16, 16)),
    )
    snapshot = Snapshot("Python", "Probe Notes", buttons, "ax")

    options = build_options(snapshot, "find the settings button and click it", "")

    assert "eyes" in {option.value for option in options}


def test_vision_choice_when_relevant_controls_are_unnamed() -> None:
    buttons = tuple(
        Element(index, "button", "", None, (10, 10 + index * 30, 80, 20))
        for index in range(3)
    )

    options = build_options(
        Snapshot("Practice App", "Practice App", buttons, "ax"),
        "click the settings button",
        "",
    )

    assert "eyes" in {option.value for option in options}


def test_no_vision_choice_when_the_goal_names_an_accessible_control() -> None:
    buttons = tuple(
        Element(index, "button", name, None, (10, 10 + index * 30, 80, 20))
        for index, name in enumerate(("Settings", "Todo list", "Canvas", "Files"))
    )

    options = build_options(
        Snapshot("Practice App", "Practice App", buttons, "ax"),
        "find the settings button and click it",
        "",
    )

    assert "eyes" not in {option.value for option in options}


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


def test_proposed_named_click_is_not_rewritten_as_vision_choice() -> None:
    goal = "find the settings button and click it"
    commands: list[Command | None] = []

    for target in ("Go", "To", "Vision Model"):
        snapshot = snapshot_with(Element(0, "button", target, None, (0, 0, 10, 10)))
        brain = FakeBrain([f'{{"action": "click", "target": "{target}"}}'])
        loop, _, _ = make_loop(FakeElements(snapshot), ["eyes"], brain=brain)

        commands.append(
            loop._propose_command(goal, snapshot, build_options(snapshot, goal, ""), {"eyes": 0.5})
        )

    assert commands == [
        Command("click", "Go"),
        Command("click", "To"),
        Command("click", "Vision Model"),
    ]


def test_proposed_click_without_target_is_not_rewritten_as_vision_choice() -> None:
    goal = "find the settings button and click it"
    snapshot = Snapshot("Tk", "Probe Notes", (), "none")
    brain = FakeBrain(['{"action": "click"}'])
    loop, _, _ = make_loop(FakeElements(snapshot), ["eyes"], brain=brain)

    command = loop._propose_command(
        goal,
        snapshot,
        build_options(snapshot, goal, ""),
        {"eyes": 0.5},
    )

    assert command == Command("click")


def test_repeated_vision_choice_clicks_for_the_goal() -> None:
    """The language model cannot see, so its words for the vision choice name no control.

    The M81 probe: the decider chose the vision choice at 41 %, and qwen3.5:4b answered the
    request for a command with the words of that choice as the name of a control.
    """
    shares = {"eyes": 0.41, "wait": 0.35, "unknown": 0.17, "ask": 0.06, "enter": 0.01}

    class UnsureOfVision(FakeDecider):
        def decide(
            self, state: dict[str, object], questions: dict[str, Any], *, image: Any = None
        ) -> Decision:
            field = next(iter(questions))
            if field == "goal_complete":
                result = FieldResult("yes", {"yes": 1.0, "no": 0.0}, 1.0)
            else:
                result = FieldResult("eyes", shares, shares["eyes"])
            return Decision({field: result}, "fake", 0.0, False)

    class ProvenExecutor:
        step = 0
        commands: list[Command] = []

        def run(self, command: Command) -> StepResult:
            self.commands.append(command)
            return StepResult(True, "Clicked settings.", changed=True)

    source = FakeElements(Snapshot("Tk", "Probe Notes", (), "none"))
    brain = FakeBrain(
        ["NONE", '{\n  "action": "click",\n  "target": "the vision model points to"\n}']
    )
    loop, _, _ = make_loop(source, ["eyes"], brain=brain)
    executor = ProvenExecutor()
    loop.decider = UnsureOfVision(["eyes"], 0.41)
    loop.executor = executor  # type: ignore[assignment]

    result = loop.run("find the settings button and click it")

    assert result.ok
    assert executor.commands == [Command("click", "find the settings button and click it")]


@pytest.mark.parametrize("confidence", [0.95, 0.41])
def test_vision_click_does_not_report_whole_request_as_control_name(
    monkeypatch: pytest.MonkeyPatch, confidence: float
) -> None:
    class VisionThenComplete:
        def decide(
            self, state: dict[str, object], questions: dict[str, Any], *, image: Any = None
        ) -> Decision:
            field = next(iter(questions))
            if field == "goal_complete":
                result = FieldResult("yes", {"yes": 1.0, "no": 0.0}, 1.0)
            else:
                probs = {"eyes": confidence, "wait": 1 - confidence}
                result = FieldResult("eyes", probs, confidence)
            return Decision({field: result}, "fake", 0.0, False)

    Clock(monkeypatch)
    pane = Pane(1, "Probe Notes")
    button = pane.button("Settings", lambda: setattr(pane, "typed", "settings"))
    desktop = Desktop(pane, tree=False)
    goal = "find the settings button and click it"
    desktop.sees[goal] = (pane.box[0] + button.box[0] + 20, pane.box[1] + button.box[1] + 15)
    executor = Executor(desktop, desktop, desktop, desktop, lambda: desktop, ask=lambda _: True)
    brain = FakeBrain(["NONE", '{"action": "click", "target": "the vision model points to"}'])
    loop = DecisionLoop(
        VisionThenComplete(),
        desktop,
        desktop,
        desktop,
        desktop,
        brain=brain if confidence < 0.6 else None,
        windows=desktop,
        executor=executor,
    )

    result = loop.run(goal)

    assert (result.ok, result.summary) == (
        True,
        "Clicked where the vision model pointed for the goal.",
    )
    assert pane.typed == "settings"


def test_decision_loop_asks_before_clicking_marked_title_bar_close_button() -> None:
    title_close = Element(1, "button", "Close", None, (760, 0, 40, 30), closes_window=True)
    dialog_close = Element(2, "button", "Close", None, (360, 260, 80, 30))
    snapshot = Snapshot("Notepad", "Untitled - Notepad", (title_close, dialog_close), "uia")
    asked: list[str] = []
    loop, _, _ = make_loop(
        FakeElements(snapshot), ["close"], confirm=lambda q: asked.append(q) or False
    )

    title_option = ActionOption("close", "click button Close", "element", title_close, "Close")
    dialog_option = ActionOption("close", "click button Close", "element", dialog_close, "Close")

    assert not loop._authorized(title_option, snapshot, "")
    assert asked == ["Allow click? This can close work that is not saved."]
    assert loop._authorized(dialog_option, snapshot, "")
    assert len(asked) == 1


def test_text_to_type_ignores_verbatim_echo_of_multi_word_task_goal() -> None:
    goal = "check whether Windows updates are available and install them"
    field = Element(0, "textbox", "Search store", "", (10, 10, 200, 24), focused=True)
    source = FakeElements(snapshot_with(field))
    brain = FakeBrain([goal])
    loop, _, _ = make_loop(source, ["done"], brain=brain)

    assert loop._text_to_type(goal) == ""


def test_propose_command_prompt_allows_open_or_switch_for_other_apps() -> None:
    goal = "check for Windows updates"
    snapshot = Snapshot(
        "Steam", "Steam", (Element(0, "textbox", "Search", "", (0, 0, 100, 20)),), "uia"
    )
    brain = FakeBrain(['{"action": "open", "target": "Settings"}'])
    loop, _, _ = make_loop(FakeElements(snapshot), ["eyes"], brain=brain)

    command = loop._propose_command(
        goal,
        snapshot,
        build_options(snapshot, goal, ""),
        {"eyes": 0.36},
    )

    assert command == Command("open", "Settings")
    system_prompt = brain.calls[0][0][0]["content"]
    assert "open or switch" in system_prompt


def test_decision_loop_forbids_system_dialog_even_when_confirm_approves() -> None:
    allow = Element(1, "button", "Allow", None, (200, 200, 80, 30))
    snapshot = Snapshot("SecurityAgent", "", (allow,), "ax")
    asked: list[str] = []
    loop, _, _ = make_loop(
        FakeElements(snapshot),
        ["e0"],
        confirm=lambda q: asked.append(q) or True,
    )
    option = ActionOption("e0", "click button Allow", "element", allow, "Allow")

    assert not loop._authorized(option, snapshot, "")
    assert asked == []



def scoped_notes() -> tuple[Desktop, Pane, Pane]:
    """A browser in front of a notes window with a Save button."""
    page = Pane(1, "Start Page", app="Browser")
    page.button("Search")
    notes = Pane(2, "Shopping list", app="Notes")
    notes.button("Save")
    return Desktop(page, notes), page, notes


def scoped_loop(desktop: Desktop, app: str, decider: FakeDecider) -> DecisionLoop:
    return DecisionLoop(
        decider,
        desktop,
        desktop,
        desktop,
        desktop,
        sleep=lambda seconds: None,
        windows=ScopedWindows(desktop, app),
    )


def test_a_scoped_step_reads_the_controls_of_the_app_while_another_app_is_in_front() -> None:
    desktop, _, _ = scoped_notes()
    decider = FakeDecider(["done"])

    result = scoped_loop(desktop, "Notes", decider).run("save the list")

    assert result.ok
    state, criteria = decider.calls[0]
    assert (state["app"], state["window"]) == ("Notes", "Shopping list")
    assert 'click button "Save"' in criteria.values()
    assert 'click button "Search"' not in criteria.values()
    assert desktop.events[0] == ("activate", "Shopping list")


def test_a_scoped_task_raises_its_app_again_when_another_app_comes_forward() -> None:
    desktop, page, notes = scoped_notes()
    notes.controls[0].act = lambda: desktop.raise_(page)
    decider = FakeDecider(["e0", "done"])

    result = scoped_loop(desktop, "Notes", decider).run("save the list")

    assert result.ok
    assert [call[0]["app"] for call in decider.calls] == ["Notes", "Notes"]
    assert desktop.events.count(("activate", "Shopping list")) == 2


def test_a_scoped_task_without_a_window_of_the_app_ends_before_its_first_action() -> None:
    desktop, _, _ = scoped_notes()
    decider = FakeDecider(["done"])
    bus = EventBus()
    ended: list[dict[str, Any]] = []
    bus.on("done", lambda **data: ended.append(data))
    loop = scoped_loop(desktop, "Calculator", decider)
    loop.bus = bus

    result = loop.run("add 2 and 2")

    assert (result.ok, result.steps, result.code) == (False, 0, "not_found")
    assert "Calculator" in result.summary
    assert "Browser, Notes" in result.fix
    assert decider.calls == []
    assert desktop.events == []
    assert [data["code"] for data in ended] == ["not_found"]


def test_a_scoped_task_stops_when_its_app_cannot_come_forward() -> None:
    desktop, _, notes = scoped_notes()
    desktop.stubborn.add(notes.id)
    decider = FakeDecider(["done"])

    result = scoped_loop(desktop, "Notes", decider).run("save the list")

    assert (result.ok, result.code) == (False, "needs_user")
    assert "Notes could not be brought to the front" in result.summary
    assert decider.calls == []


def switch_that_toggles(clock: Clock, seconds: float) -> tuple[FakeElements, RecordingActuator]:
    """A switch that changes on every click, and every click takes seconds."""
    switch = Element(0, "switch", "Dark mode", None, (10, 10, 10, 20), checked=False)
    source = FakeElements(snapshot_with(switch))
    actuator = RecordingActuator()

    def clicked() -> None:
        current = source.current.elements[0]
        source.current = snapshot_with(
            Element(0, "switch", "Dark mode", None, switch.box, checked=not current.checked)
        )
        clock.sleep(seconds)

    actuator.on_click = clicked
    return source, actuator


def test_time_budget_stops_before_the_first_step_that_would_start_late(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = Clock(monkeypatch)
    source, actuator = switch_that_toggles(clock, 4)
    loop, _, _ = make_loop(source, lambda state, criteria: "e0")
    loop.actuator = actuator

    result = loop.run("Keep switching dark mode", max_seconds=10)

    # Steps start at 0, 4 and 8 seconds. The fourth would start at 12.
    assert len(actuator.events) == 3
    assert (result.ok, result.code, result.steps) == (False, "limit", 3)
    assert result.summary == "Reached the 10-second limit"
    assert "max_seconds" in result.fix


def test_no_time_budget_keeps_the_step_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = Clock(monkeypatch)
    source, actuator = switch_that_toggles(clock, 4)
    loop, _, _ = make_loop(source, lambda state, criteria: "e0")
    loop.actuator = actuator

    result = loop.run("Keep switching dark mode", max_steps=5, max_seconds=0)

    assert len(actuator.events) == 5
    assert (result.code, result.summary, result.fix) == ("limit", "Reached the 5-step limit", "")


def test_negative_time_budget_is_refused() -> None:
    button = Element(0, "button", "OK", None, (0, 0, 9, 9))
    loop, _, _ = make_loop(FakeElements(snapshot_with(button)), [])

    with pytest.raises(ValueError, match="max_seconds"):
        loop.run("Press OK", max_seconds=-1)


@pytest.mark.parametrize("intent", ["act", "answer"])
def test_time_used_up_by_routing_starts_no_more_model_work(
    monkeypatch: pytest.MonkeyPatch, intent: str
) -> None:
    clock = Clock(monkeypatch)
    field = Element(0, "textbox", "New task", "", (10, 10, 100, 20), focused=True)
    brain = FakeBrain(["Buy milk"])

    def slow_router(state: dict[str, object], criteria: dict[str, str]) -> str:
        clock.sleep(2)  # The routing decision takes longer than the whole budget.
        return intent

    loop, actuator, decider = make_loop(
        FakeElements(snapshot_with(field)), slow_router, brain=brain
    )

    result = loop.run("Add Buy milk as a todo", mode="auto", max_seconds=1)

    assert (result.ok, result.code, result.steps) == (False, "limit", 0)
    assert "max_seconds" in result.fix
    assert len(decider.calls) == 1
    assert brain.calls == []
    assert actuator.events == []
