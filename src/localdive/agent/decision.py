from __future__ import annotations

import difflib
import inspect
import json
import re
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from functools import partial
from pathlib import Path
from typing import Any

from PIL import Image

from localdive.a11y.types import Element, ElementSource, Snapshot
from localdive.agent.commands import ACTIONS, Command
from localdive.agent.executor import Executor, StepResult
from localdive.agent.prompts import ANSWER_PROMPT, with_context, with_wishes
from localdive.agent.result import (
    AgentResult,
    CommandFailed,
    ConfirmationUnavailable,
    declined,
    failure,
    time_limit,
)
from localdive.agent.route import route
from localdive.agent.scope import ScopedWindows
from localdive.agent.targets import normal
from localdive.decide.types import UNKNOWN, Decider, Decision, FieldResult, Question
from localdive.events import EventBus
from localdive.interfaces import TTS, Actuator, Brain, Grounder, Overlay, Point, Screen, Shot
from localdive.perception.screen import downscale
from localdive.perception.windows import Window, WindowSource, make_windows
from localdive.providers.openai_compat import vision_message
from localdive.safety.killswitch import KillSwitch, PausedError, StoppedError
from localdive.safety.policy import SafetyPolicy

_FIELD_ROLES = {"textbox", "combobox"}
_TOGGLE_ROLES = {"checkbox", "radio", "switch"}
_WORDS = re.compile(r"[a-z0-9]+")
_COMMAND_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {
            "type": "string",
            "enum": [
                "open",
                "goto",
                "click",
                "double_click",
                "right_click",
                "toggle",
                "set",
                "type",
                "search",
                "press",
                "scroll",
                "drag",
                "switch",
                "close",
                "minimize",
                "wait",
                "point",
            ],
        },
        "target": {"type": "string"},
        "text": {"type": "string"},
        "keys": {"type": "array", "items": {"type": "string"}},
        "on": {"type": "boolean"},
        "direction": {"type": "string"},
        "amount": {"type": "integer"},
        "to": {"type": "string"},
        "seconds": {"type": "number"},
    },
    "required": ["action"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class ActionOption:
    value: str
    text: str
    kind: str
    element: Element | None = None
    target: str = ""


def _tokens(text: str) -> set[str]:
    return set(_WORDS.findall(text.lower()))


def _relevance(element: Element, goal: str, text_to_type: str) -> float:
    query = f"{goal} {text_to_type}".strip().lower()
    label = f"{element.role} {element.name}".strip().lower()
    query_tokens = _tokens(query)
    label_tokens = _tokens(label)
    overlap = len(query_tokens & label_tokens) / max(len(label_tokens), 1)
    ratio = difflib.SequenceMatcher(None, query, label).ratio()
    focused_boost = 0.05 if element.focused else 0.0
    return overlap * 2 + ratio + focused_boost


def rank_elements(
    elements: tuple[Element, ...],
    goal: str,
    text_to_type: str = "",
) -> list[Element]:
    """Rank enabled elements by goal overlap, fuzzy similarity and reading order."""
    enabled = [element for element in elements if element.enabled]
    return sorted(
        enabled,
        key=lambda element: (
            -_relevance(element, goal, text_to_type),
            element.box[1],
            element.box[0],
            element.id,
        ),
    )


def _named_in(element: Element, goal: str, text_to_type: str) -> bool:
    """Whether the goal says the name of the control."""
    name = normal(element.name or "")
    wanted = normal(f"{goal} {text_to_type}".strip())
    return bool(name) and re.search(rf"(?<!\w){re.escape(name)}(?!\w)", wanted) is not None


def _quoted_text(goal: str) -> str:
    match = re.search(r'"([^"]+)"|\'([^\']+)\'', goal)
    if match is None:
        return ""
    return match.group(1) if match.group(1) is not None else match.group(2)


def _contains_text(element: Element, text_to_type: str) -> bool:
    return bool(text_to_type) and text_to_type in (element.value or "")


def _element_option(element: Element, text_to_type: str) -> ActionOption:
    value = f"e{element.id}"
    name = element.name or element.role
    if element.role in _FIELD_ROLES:
        if text_to_type and not _contains_text(element, text_to_type):
            text = f'type "{text_to_type}" into {element.role} "{name}"'
            return ActionOption(value, text, "type_element", element)
        return ActionOption(value, f'click into {element.role} "{name}"', "element", element)
    if element.role in _TOGGLE_ROLES and element.checked is not None:
        direction = "off" if element.checked else "on"
        return ActionOption(value, f'turn {direction} {element.role} "{name}"', "element", element)
    return ActionOption(value, f'click {element.role} "{name}"', "element", element)


def build_options(
    snapshot: Snapshot,
    goal: str,
    text_to_type: str,
    *,
    eyes_available: bool = True,
) -> list[ActionOption]:
    ranked = rank_elements(snapshot.elements, goal, text_to_type)
    options = [_element_option(element, text_to_type) for element in ranked[:9]]
    relevant = sum(_relevance(element, goal, text_to_type) >= 0.45 for element in ranked)
    named = any(_named_in(element, goal, text_to_type) for element in ranked)
    if eyes_available and (relevant < 3 or not named or snapshot.source == "none"):
        options.append(
            ActionOption(
                "eyes",
                "click what the vision model points to for the goal",
                "eyes",
                target=goal,
            )
        )

    focused = next((element for element in snapshot.elements if element.focused), None)
    if (
        text_to_type
        and focused is not None
        and focused.role in _FIELD_ROLES
        and not _contains_text(focused, text_to_type)
    ):
        options.append(ActionOption("type", f'type "{text_to_type}"', "type"))
    options.extend(
        [
            ActionOption("enter", "press enter", "enter"),
            ActionOption("scroll_down", "scroll down", "scroll_down"),
            ActionOption("scroll_up", "scroll up", "scroll_up"),
            ActionOption("wait", "wait for the screen to update", "wait"),
            ActionOption("done", "the goal is complete", "done"),
            ActionOption("ask", "ask the user a question first", "ask"),
        ]
    )
    return options


def _focused_state(snapshot: Snapshot) -> dict[str, object] | None:
    focused = next((element for element in snapshot.elements if element.focused), None)
    if focused is None:
        return None
    return {"role": focused.role, "name": focused.name, "value": focused.value}


def _snapshot_signature(snapshot: Snapshot) -> tuple[object, ...]:
    return (
        _focused_state(snapshot),
        tuple(
            (element.id, element.role, element.name, element.value, element.checked)
            for element in snapshot.elements
        ),
    )


def _screen_signature(shot: Shot) -> bytes:
    grayscale = shot.image.convert("L").resize((64, 64), Image.Resampling.BILINEAR)
    return grayscale.tobytes()


def _brain_step(
    brain: Brain,
    messages: list[dict],
    stop: KillSwitch,
    **kwargs: object,
) -> Any:
    parameters = inspect.signature(brain.step).parameters
    accepts_kwargs = any(
        parameter.kind is inspect.Parameter.VAR_KEYWORD for parameter in parameters.values()
    )
    supported = {
        name: value for name, value in kwargs.items() if accepts_kwargs or name in parameters
    }
    return stop.during(lambda: brain.step(messages, [], **supported))


class DecisionLoop:
    def __init__(
        self,
        decider: Decider,
        elements: ElementSource,
        screen: Screen,
        grounder: Grounder,
        actuator: Actuator,
        *,
        brain: Brain | None = None,
        overlay: Overlay | None = None,
        confirm: Callable[[str], bool] | None = None,
        tts: TTS | None = None,
        bus: EventBus | None = None,
        policy: SafetyPolicy | None = None,
        stop: KillSwitch | None = None,
        act_min_confidence: float = 0.6,
        max_side: int = 1280,
        sleep: Callable[[float], None] = time.sleep,
        log_path: Path | None = None,
        instructions: str = "",
        windows: WindowSource | None = None,
        executor: Executor | None = None,
    ) -> None:
        self.windows = windows or make_windows()
        # A scoped source keeps every step in the windows of one app.
        self._scope = self.windows if isinstance(self.windows, ScopedWindows) else None
        self.decider = decider
        self.elements = elements
        self.screen = screen
        self.grounder = grounder
        self.actuator = actuator
        self.brain = brain
        self.overlay = overlay
        self.confirm = confirm
        self.tts = tts
        self.bus = bus or EventBus()
        self.policy = policy or SafetyPolicy()
        self.stop = stop or KillSwitch()
        self.stop.bind(self.bus)
        self.act_min_confidence = act_min_confidence
        self.max_side = max_side
        self._sleep = sleep
        self._log_path = log_path
        self.instructions = instructions
        self.executor = executor
        self._context = ""
        self._history: list[str] = []
        self._eyes_available = True
        self._unchanged = 0
        self._max_seconds = 0.0
        self._deadline: float | None = None

    def run(
        self,
        goal: str,
        mode: str = "do",
        max_steps: int = 25,
        context: str = "",
        max_seconds: float = 0,
    ) -> AgentResult:
        """max_seconds stops the task before a step that would start later. 0: no time limit."""
        if not goal.strip():
            raise ValueError("A goal is required")
        if max_steps < 1:
            raise ValueError("max_steps must be positive")
        if max_seconds < 0:
            raise ValueError("max_seconds must not be negative")
        self._max_seconds = max_seconds
        # Routing a request in auto mode counts against the time too.
        self._deadline = time.monotonic() + max_seconds if max_seconds > 0 else None
        normalized = mode.strip().lower()
        if normalized not in {"do", "show", "auto"}:
            raise ValueError("Mode must be 'do', 'show' or 'auto'")
        self.stop.reset()
        self._context = context
        self._history = []
        self._eyes_available = True
        self._unchanged = 0
        if self._scope is not None:
            try:
                self._scope.bring_forward()
            except CommandFailed as exc:
                # Nothing was done yet, so the task ends before its first action.
                return self._end(failure(exc))
        try:
            if normalized == "auto":
                return self._route(goal, max_steps)
            return self._run_actions(goal, normalized, max_steps)
        except StoppedError as exc:
            return self._end(failure(exc))

    def _run_actions(self, goal: str, mode: str, max_steps: int) -> AgentResult:
        text_to_type = self._text_to_type(goal)
        for step in range(1, max_steps + 1):
            try:
                proposed: Command | None = None
                self.stop.wait()
                if self._out_of_time():
                    return self._end(time_limit(step - 1, self._max_seconds))
                self.bus.emit("status", status="Thinking")
                self.bus.emit("step", step=step, max_steps=max_steps)
                if self.overlay is not None:
                    self.overlay.clear()
                window = self._scope.bring_forward() if self._scope is not None else None
                shot = self.screen.capture()
                snapshot = self._snapshot(window)
                options = build_options(
                    snapshot,
                    goal,
                    text_to_type,
                    eyes_available=self._eyes_available,
                )
                if self.executor is not None and not self._history:
                    options = [option for option in options if option.kind != "done"]
                state: dict[str, object] = {
                    "goal": goal,
                    "text_to_type": text_to_type,
                    "app": snapshot.app,
                    "window": snapshot.window,
                    "focused": _focused_state(snapshot),
                    "step": f"{step} of {max_steps}",
                    "history": "\n".join(self._history[-5:]) or "No actions yet.",
                }
                if self._context:
                    state["conversation"] = self._context
                question = Question(
                    type="choice",
                    criteria={option.value: option.text for option in options},
                    abstain=True,
                )
                model_image, _ = downscale(shot.image, self.max_side)
                decision = self.stop.during(
                    partial(
                        self.decider.decide,
                        state,
                        {"action": question},
                        image=model_image,
                    )
                )
                field = decision.fields["action"]
                self._emit_decision("action", options, field, decision)
                option = self._selected_option(options, field)
                if option is None:
                    unsure = self._low_confidence(options, field)
                    return self._finish(False, unsure, step, code="needs_user")

                if mode == "do" and (
                    field.value == UNKNOWN or field.confidence < self.act_min_confidence
                ):
                    unsure = self._low_confidence(options, field)
                    if self.executor is not None and self.brain is not None:
                        proposed = self._propose_command(goal, snapshot, options, field.probs)
                    if proposed is None:
                        if not self._has_confirmer():
                            return self._finish(False, unsure, step, code="needs_user")
                        prompt = self._confidence_prompt(option)
                        try:
                            approved = self._ask(prompt, option.value)
                        except ConfirmationUnavailable as exc:
                            return self._finish(False, unsure, step, str(exc), "needs_user")
                        if not approved:
                            return self._end(declined(step))

                if proposed is None and option.kind == "done":
                    self._emit_action("done", option, step)
                    return self._finish(True, "Goal complete", step)
                if proposed is None and option.kind == "ask":
                    if not self._has_confirmer():
                        return self._finish(
                            False, "User input is required", step, code="needs_user"
                        )
                    answer = self._ask("What should I do before continuing?", "ask")
                    self._history.append(f"asked user: {'yes' if answer else 'no'}")
                    continue
                if self.executor is not None:
                    self.executor.step = step
                    if proposed is not None:
                        result = self.executor.run(proposed)
                        vision_click = proposed == Command("click", goal)
                    else:
                        result = self._execute_proven(option, goal, text_to_type, mode)
                        vision_click = mode != "show" and option.kind == "eyes"
                    if not result.ok:
                        return self._end(
                            AgentResult(
                                False,
                                result.error,
                                step,
                                result.reason,
                                result.code,
                                result.fix,
                            )
                        )
                    summary = (
                        "Clicked where the vision model pointed for the goal."
                        if vision_click and result.changed and result.how == "eyes"
                        else result.summary
                    )
                    if mode == "show" or (
                        not result.changed and "already" in result.summary.lower()
                    ):
                        return self._finish(True, summary, step)
                    if not result.changed:
                        reason = f"{result.summary} The result could not be proved."
                        return self._finish(False, reason, step, code="unverified")
                    if self._complete(goal, summary, step):
                        return self._finish(True, summary, step)
                else:
                    if mode == "do" and not self._authorized(option, snapshot, text_to_type):
                        return self._end(declined(step))
                    self._emit_action("planned", option, step)
                    summary = self._execute(option, goal, shot, text_to_type, mode)
                    self._emit_action("done", option, step)
                self._history.append(summary)
                after_shot = self.screen.capture()
                after_snapshot = self._snapshot(self._scoped_window())
                changed = _screen_signature(shot) != _screen_signature(
                    after_shot
                ) or _snapshot_signature(snapshot) != _snapshot_signature(after_snapshot)
                self._unchanged = 0 if changed else self._unchanged + 1
                if self._unchanged >= 3:
                    summary = "Stopped after three steps without change"
                    return self._finish(False, summary, step, code="unverified")
            except PausedError:
                continue
            except Exception as exc:
                return self._end(failure(exc, step))
        return self._finish(False, f"Reached the {max_steps}-step limit", max_steps, code="limit")

    def _scoped_window(self) -> Window | None:
        return self._scope.target() if self._scope is not None else None

    def _snapshot(self, window: Window | None) -> Snapshot:
        """Read window, or the window the user means when there is no scope."""
        if window is None:
            return self.elements.snapshot()
        return self.elements.snapshot(window=window)

    def _propose_command(
        self,
        goal: str,
        snapshot: Snapshot,
        options: list[ActionOption],
        shares: dict[str, float],
    ) -> Command | None:
        """Ask the language model for one command when the decider is genuinely unsure.

        The language model cannot see, so it gets the choices in the order of the decider with the
        share of each. When it repeats the vision choice in its own words, the command is the
        click on what the vision model finds for the goal.
        """
        assert self.brain is not None
        likely = sorted(options, key=lambda option: shares.get(option.value, 0.0), reverse=True)
        visible = "\n".join(
            f"- {option.text} ({shares.get(option.value, 0.0):.0%})"
            for option in likely
            if option.kind != "done"
        )
        system = with_wishes(
            "Choose exactly one safe next screen command as JSON. Use a visible control name when "
            "the current window fits the goal, or use open or switch when the goal belongs to "
            "another app. Do not claim completion and do not ask the user.",
            self.instructions,
        )
        prompt = (
            f"Goal: {with_context(goal, self._context)}\n"
            f"App: {snapshot.app}\nWindow: {snapshot.window}\n"
            f"Visible choices, with the share of the decision model:\n{visible}"
        )
        reply = _brain_step(
            self.brain,
            [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            self.stop,
            schema=_COMMAND_SCHEMA,
            max_tokens=120,
        )
        try:
            raw = json.loads(reply.content or "{}")
            action = str(raw.pop("action"))
            if action not in ACTIONS or action in {"answer", "ask"}:
                return None
            fields = Command.__dataclass_fields__
            values = {name: value for name, value in raw.items() if name in fields}
            if "keys" in values:
                values["keys"] = tuple(str(key) for key in values["keys"] or ())
            command = Command(action, **values)
        except (KeyError, TypeError, ValueError):
            return None
        vision = next((option for option in options if option.kind == "eyes"), None)
        target = str(command.target or "").strip()
        target_name = normal(target)
        named = bool(target_name) and any(
            normal(element.name or "") == target_name for element in snapshot.elements
        )
        words = _WORDS.findall(target.lower())
        if (
            vision is not None
            and command.action == "click"
            and not named
            and len(words) >= 2
            and all(word in _tokens(vision.text) for word in words)
        ):
            return Command("click", goal)
        return command

    def _execute_proven(
        self,
        option: ActionOption,
        goal: str,
        text_to_type: str,
        mode: str,
    ) -> StepResult:
        """Run the selected action through the shared executor and its proof checks."""
        assert self.executor is not None
        target = option.target or (
            (option.element.name or option.element.role) if option.element is not None else ""
        )
        if mode == "show":
            if not target:
                return StepResult(True, option.text)
            return self.executor.run(Command("point", target))
        if option.kind == "type_element":
            command = Command("type", target, text=text_to_type)
        elif option.kind == "type":
            command = Command("type", text=text_to_type)
        elif option.kind == "eyes":
            command = Command("click", goal)
        elif option.kind == "element" and option.element is not None:
            if option.element.role in _TOGGLE_ROLES and option.element.checked is not None:
                command = Command("toggle", target, on=not option.element.checked)
            else:
                selected = option.element.role in {"listitem", "radio", "tab"}
                command = Command("click", target, on=True if selected else None)
        elif option.kind == "enter":
            command = Command("press", keys=("enter",))
        elif option.kind in {"scroll_down", "scroll_up"}:
            command = Command("scroll", direction=option.kind.removeprefix("scroll_"), amount=5)
        elif option.kind == "wait":
            command = Command("wait", seconds=0.5)
        else:
            return StepResult(
                False,
                f"The selected action {option.kind} cannot be executed.",
                f"The selected action {option.kind} cannot be executed.",
                code="unverified",
                reason="It is not a screen command.",
            )
        return self.executor.run(command)

    def _complete(self, goal: str, result: str, step: int) -> bool:
        """Ask about completion only after the executor proved a visible change."""
        state: dict[str, object] = {
            "goal": goal,
            "last_result": result,
            "history": "\n".join([*self._history[-4:], result]),
        }
        if self._context:
            state["conversation"] = self._context
        while True:
            self.stop.wait()
            shot = self.screen.capture()
            image, _ = downscale(shot.image, self.max_side)
            try:
                decision = self.stop.during(
                    partial(
                        self.decider.decide,
                        state,
                        {"goal_complete": Question(type="noul")},
                        image=image,
                    )
                )
                break
            except PausedError:
                # The action was already proved. Recheck completion on the fresh screen after
                # the person is done, without running the action a second time.
                continue
        field = decision.fields["goal_complete"]
        self.bus.emit(
            "decision",
            question="goal_complete",
            options=[
                {
                    "value": "no",
                    "text": "the goal still needs work",
                    "probability": field.probs.get("no", 0.0),
                },
                {
                    "value": "yes",
                    "text": "the goal is complete",
                    "probability": field.probs.get("yes", 0.0),
                },
            ],
            chosen=field.value,
            confidence=field.confidence,
            calibrated=decision.calibrated,
            step=step,
        )
        return field.value == "yes"

    def _route(self, request: str, max_steps: int) -> AgentResult:
        try:
            intent = self.stop.during(
                lambda: route(
                    request,
                    self._context,
                    self.decider,
                    self.bus,
                    can_answer=self.brain is not None,
                )
            )
            # Routing can use up the time. Then no branch may start more model work.
            if self._out_of_time():
                return self._end(time_limit(0, self._max_seconds))
            if intent in ("act", "show"):
                return self._run_actions(request, "do" if intent == "act" else "show", max_steps)
            if intent == "answer":
                return self._answer(request, self._snapshot(self._scoped_window()))
            unclear = "I am not sure what you want. Please say it in other words."
            return self._finish(False, unclear, 1, code="needs_user")
        except Exception as exc:
            return self._end(failure(exc, 1))

    def _answer(self, request: str, snapshot: Snapshot) -> AgentResult:
        if self.brain is None:
            return self._finish(False, "No language model is configured for replies", 1)
        prompt = f"Answer this request briefly: {with_context(request, self._context)}"
        use_vision = bool(getattr(self.brain, "vision", False))
        if use_vision:
            shot = self.screen.capture()
            image, _ = downscale(shot.image, self.max_side)
            message = vision_message(prompt, image)
        else:
            names = ", ".join(element.name for element in snapshot.elements if element.name)
            message = {
                "role": "user",
                "content": f"{prompt}\nVisible elements: {names or 'Unavailable'}",
            }
        reply = _brain_step(
            self.brain,
            [
                {"role": "system", "content": with_wishes(ANSWER_PROMPT, self.instructions)},
                message,
            ],
            self.stop,
        )
        answer = (reply.content or "").strip()
        if not answer:
            return self._finish(False, "The language model returned an empty reply", 1)
        self.bus.emit("transcript", text=answer, final=True)
        self.bus.emit("say", text=answer)
        if self.tts is not None:
            self.tts.speak(answer)
        return self._finish(True, answer, 1)

    def _text_to_type(self, goal: str) -> str:
        quoted = _quoted_text(goal)
        if quoted or self.brain is None:
            return quoted
        reply = _brain_step(
            self.brain,
            [
                {
                    "role": "system",
                    "content": (
                        "Return only the exact text the user wants typed into a field, "
                        "or NONE if the user is giving a task instruction rather than text to type."
                    ),
                },
                {"role": "user", "content": with_context(goal, self._context)},
            ],
            self.stop,
            temperature=0,
            max_tokens=40,
        )
        text = (reply.content or "").strip()
        if not text or text.upper() == "NONE":
            return ""
        # Models sometimes echo back an entire unquoted multi-word task instruction instead of NONE.
        if len(goal.split()) >= 4 and normal(text) == normal(goal):
            return ""
        return text

    def _selected_option(
        self,
        options: list[ActionOption],
        field: FieldResult,
    ) -> ActionOption | None:
        by_value = {option.value: option for option in options}
        if field.value in by_value:
            return by_value[field.value]
        known = [(field.probs.get(option.value, 0.0), option) for option in options]
        if not known:
            return None
        return max(known, key=lambda item: item[0])[1]

    def _low_confidence(self, options: list[ActionOption], field: FieldResult) -> str:
        ranked = sorted(options, key=lambda option: field.probs.get(option.value, 0), reverse=True)
        choices = "; ".join(
            f"{option.text} ({field.probs.get(option.value, 0):.0%})" for option in ranked[:3]
        )
        return f"Confidence too low to act: {choices}"

    @staticmethod
    def _confidence_prompt(option: ActionOption) -> str:
        return f"Should I {option.text}?"

    def _has_confirmer(self) -> bool:
        return self.confirm is not None or (
            self.overlay is not None and hasattr(self.overlay, "ask_confirm")
        )

    def _ask(self, prompt: str, action: str) -> bool:
        self.bus.emit("confirm_request", prompt=prompt, action=action, arguments={})
        if self.confirm is not None:
            approved = self.confirm(prompt)
        elif self.overlay is not None and hasattr(self.overlay, "ask_confirm"):
            approved = self.overlay.ask_confirm(prompt)
        else:
            approved = False
        self.bus.emit("confirm_reply", approved=approved, action=action)
        return approved

    def _option_action(self, option: ActionOption, text_to_type: str) -> tuple[str, dict[str, Any]]:
        element = option.element
        target = option.target or ((element.name or element.role) if element is not None else "")
        if option.kind == "type_element":
            return "type_text", {"target": target, "text": text_to_type}
        if option.kind == "type":
            return "type_text", {"target": target, "text": text_to_type}
        if option.kind in {"element", "eyes"}:
            return "click", {"target": target}
        if option.kind == "enter":
            return "press_keys", {"keys": ["enter"]}
        if option.kind in {"scroll_down", "scroll_up"}:
            return "scroll", {"direction": option.kind.removeprefix("scroll_"), "amount": 5}
        return option.kind, {}

    def _authorized(
        self,
        option: ActionOption,
        snapshot: Snapshot,
        text_to_type: str,
    ) -> bool:
        if self.policy.dry_run:
            return True
        action, arguments = self._option_action(option, text_to_type)
        closes_window = bool(option.element and option.element.closes_window)
        decision = self.policy.evaluate(
            action,
            arguments,
            snapshot.window,
            window_app=snapshot.app,
            closes_window=closes_window,
        )
        if decision.forbidden:
            return False
        if not decision.confirmation_required:
            return True
        return self._ask(f"Allow {action}? {decision.reason}", action)

    def _execute(
        self,
        option: ActionOption,
        goal: str,
        shot: Shot,
        text_to_type: str,
        mode: str,
    ) -> str:
        if mode == "show":
            return self._execute_show(option, goal, shot)
        dry_run = self.policy.dry_run
        if option.kind == "eyes":
            point = self.grounder.locate(shot, goal, self.windows.target())
            if not point.found:
                self._eyes_available = False
                return "vision target not found"
            self._show(point, "Would click" if dry_run else "Click")
            if not dry_run:
                self.actuator.click(point.x, point.y)
            return f"clicked vision target: {'previewed' if dry_run else 'screen checked'}"
        element = option.element
        if element is not None:
            point = Point(*element.center, box=element.box)
            self._show(point, "Would click" if dry_run else "Click")
            if not dry_run:
                self.actuator.click(*element.center)
            if option.kind == "type_element" and not dry_run:
                self.actuator.type_text(text_to_type)
            return f"{option.text}: {'previewed' if dry_run else 'screen checked'}"
        if option.kind == "type" and not dry_run:
            self.actuator.type_text(text_to_type)
        elif option.kind == "enter" and not dry_run:
            self.actuator.press_keys(["enter"])
        elif option.kind in {"scroll_down", "scroll_up"} and not dry_run:
            self.actuator.scroll(option.kind.removeprefix("scroll_"), 5)
        elif option.kind == "wait" and not dry_run:
            self._sleep(0.5)
        return f"{option.text}: {'previewed' if dry_run else 'screen checked'}"

    def _execute_show(self, option: ActionOption, goal: str, shot: Shot) -> str:
        if option.kind == "eyes":
            point = self.grounder.locate(shot, goal, self.windows.target())
            if not point.found:
                self._eyes_available = False
                return "vision target not found"
            self._show(point, f'Click "{goal}"')
            return f'pointed at vision target "{goal}"'
        if option.element is not None:
            element = option.element
            point = Point(*element.center, box=element.box)
            self._show(point, f'Click "{element.name}"')
            return f'pointed at {element.role} "{element.name}"'
        if self.overlay is not None:
            self.overlay.set_status(option.text)
        return option.text

    def _show(self, point: Point, label: str) -> None:
        self.bus.emit("point", point=point, target=label, note=point.note)
        if self.overlay is not None:
            self.overlay.show_point(point, label)

    def _emit_decision(
        self,
        question: str,
        options: list[ActionOption],
        field: FieldResult,
        decision: Decision,
    ) -> None:
        self.bus.emit(
            "decision",
            question=question,
            options=[
                {
                    "value": option.value,
                    "text": option.text,
                    "probability": field.probs.get(option.value, 0.0),
                }
                for option in options
            ],
            chosen=field.value,
            confidence=field.confidence,
            calibrated=decision.calibrated,
        )
        selected = self._selected_option(options, field)
        if self.overlay is not None and selected is not None:
            self.overlay.set_status(f"{selected.text} ({field.confidence:.0%})")

    def _emit_action(self, status: str, option: ActionOption, step: int) -> None:
        action, arguments = self._option_action(option, "")
        self.bus.emit(
            "action",
            status=status,
            action=action,
            arguments=arguments,
            step=step,
            error="",
        )
        if self._log_path is None:
            return
        logged = dict(arguments)
        if "text" in logged:
            logged["text"] = "[text omitted]"
        record = {
            "time": datetime.now(timezone.utc).isoformat(),
            "status": status,
            "action": action,
            "arguments": logged,
            "step": step,
            "error": "",
        }
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        with self._log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    def _out_of_time(self) -> bool:
        return self._deadline is not None and time.monotonic() >= self._deadline

    def _finish(
        self, ok: bool, summary: str, steps: int, reason: str = "", code: str = ""
    ) -> AgentResult:
        code = code or ("done" if ok else "error")
        return self._end(AgentResult(ok, summary, steps, reason, code))

    def _end(self, result: AgentResult) -> AgentResult:
        self.bus.emit("status", status="Done" if result.ok else "Stopped")
        self.bus.emit("done", **asdict(result))
        return result
