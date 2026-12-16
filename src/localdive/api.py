from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
from platformdirs import user_data_dir

from localdive import __version__
from localdive.a11y.types import ElementSource
from localdive.agent import route as router
from localdive.agent.decision import DecisionLoop
from localdive.agent.loop import AgentLoop
from localdive.agent.result import AgentResult, failure
from localdive.config import load_config, resolve_decider
from localdive.decide.types import Decider
from localdive.events import EventBus
from localdive.grounding.grounder import VLMLocator, adapter_for
from localdive.interfaces import STT, TTS, Actuator, Brain, Grounder, Overlay, Point, Screen, Shot
from localdive.perception.screen import MSSScreen, downscale, png_base64
from localdive.perception.windows import Window, WindowSource, make_windows
from localdive.providers import make_brain
from localdive.report import logged_run
from localdive.safety.killswitch import KillSwitch
from localdive.safety.policy import SafetyPolicy

if TYPE_CHECKING:
    from localdive.voice.setup import VoiceSetup


class _UnavailableGrounder:
    def locate(self, shot: Shot, target: str, window: Window | None = None) -> Point:
        return Point(0, 0, found=False, note="No vision model is configured")


class Runtime:
    def __init__(
        self,
        config: dict[str, Any],
        *,
        screen: Screen | None = None,
        actuator: Actuator | None = None,
        brain: Brain | None = None,
        grounder: Grounder | None = None,
        overlay: Overlay | None = None,
        tts: TTS | None = None,
        stt: STT | None = None,
        listener: Callable[[float], tuple[np.ndarray, int]] | None = None,
        bus: EventBus | None = None,
        stop: KillSwitch | None = None,
        decider: Decider | None = None,
        elements: ElementSource | None = None,
        windows: WindowSource | None = None,
    ) -> None:
        self.config = config
        self.windows = windows or make_windows()
        self.bus = bus or EventBus()
        self.stop = stop or KillSwitch()
        self.screen = screen or MSSScreen()
        self.overlay = overlay
        self.tts = tts
        self.stt = stt
        self.listener = listener
        self._actuator = actuator
        self._brain = brain
        self._grounder = grounder
        self._decider = decider
        self._elements = elements
        self._voice: VoiceSetup | None = None

    def get_actuator(self) -> Actuator:
        if self._actuator is None:
            from localdive.actions.input import PynputActuator

            self._actuator = PynputActuator(stop=self.stop)
        return self._actuator

    def get_brain(self) -> Brain:
        if self._brain is None:
            self._brain = make_brain(self.config.get("brain", {}), on_event=self._model_event)
        return self._brain

    def get_optional_brain(self) -> Brain | None:
        if self._brain is None and not self.config.get("brain", {}).get("model"):
            return None
        return self.get_brain()

    def get_grounder(self) -> Grounder:
        if self._grounder is None:
            eyes = self.config.get("eyes", {})
            if eyes:
                brain = make_brain(eyes, role="eyes", on_event=self._model_event)
                adapter = adapter_for(str(eyes.get("adapter", "generic-json")))
            else:
                optional_brain = self.get_optional_brain()
                if optional_brain is None:
                    self._grounder = _UnavailableGrounder()
                    return self._grounder
                brain = optional_brain
                adapter = adapter_for("generic-json")
            self._grounder = VLMLocator(brain, adapter)
        return self._grounder

    def get_decider(self) -> Decider:
        if self._decider is None:
            from localdive.decide import make_decider

            self._decider = make_decider(resolve_decider(self.config))
        return self._decider

    def get_elements(self) -> ElementSource:
        if self._elements is None:
            from localdive.a11y import make_source

            self._elements = make_source()
        return self._elements

    def get_voice(self) -> "VoiceSetup":
        """The microphone and the voice. Each part loads when it is used for the first time."""
        if self._voice is None:
            from localdive.voice.setup import VoiceSetup

            self._voice = VoiceSetup(self.config)
        return self._voice

    def has_voice(self) -> bool:
        from localdive.voice.setup import VoiceUnavailable

        try:
            return self.tts is not None or not self.get_voice().missing()
        except VoiceUnavailable:
            return False

    def _model_event(self, event: dict[str, Any]) -> None:
        self.bus.emit("model", **event)


_runtime: Runtime | None = None
_config: dict[str, Any] | None = None
_risk_allowed: ContextVar[bool] = ContextVar("risk_allowed", default=False)
_task_confirmer: ContextVar[Callable[[str], bool] | None] = ContextVar(
    "task_confirmer",
    default=None,
)


def configure(config: dict[str, Any]) -> None:
    global _config, _runtime
    _config = config
    _runtime = None


def use_runtime(runtime: Runtime) -> None:
    global _runtime
    _runtime = runtime


def attach_overlay(overlay: Overlay) -> None:
    _get_runtime().overlay = overlay


def attach_voice(
    *,
    tts: TTS | None = None,
    stt: STT | None = None,
    listener: Callable[[float], tuple[np.ndarray, int]] | None = None,
) -> None:
    runtime = _get_runtime()
    runtime.tts = tts
    runtime.stt = stt
    runtime.listener = listener


def _get_runtime() -> Runtime:
    global _runtime
    if _runtime is None:
        _runtime = Runtime(_config if _config is not None else load_config())
    return _runtime


def _policy(runtime: Runtime) -> SafetyPolicy:
    return SafetyPolicy(
        yolo=bool(
            runtime.config.get("allow_risky") or runtime.config.get("yolo") or _risk_allowed.get()
        ),
        dry_run=bool(runtime.config.get("dry_run")),
    )


def _authorize(action: str, arguments: dict[str, Any]) -> dict[str, Any] | None:
    """Ask for a risky action. Returns the answer for the caller when it must not happen."""
    runtime = _get_runtime()
    policy = _policy(runtime)
    if policy.dry_run:
        return None
    window = runtime.windows.target()
    decision = policy.evaluate(action, arguments, window.title if window else "")
    if not decision.confirmation_required:
        return None
    prompt = f"Allow {action}? {decision.reason}"
    runtime.bus.emit("confirm_request", prompt=prompt, action=action, arguments=arguments)
    confirmer = _task_confirmer.get()
    approved = (
        confirmer(prompt)
        if confirmer is not None
        else runtime.overlay.ask_confirm(prompt)
        if runtime.overlay is not None
        else False
    )
    runtime.bus.emit("confirm_reply", approved=approved, action=action)
    if approved:
        return None
    if confirmer is not None or runtime.overlay is not None:
        return {
            "ok": False,
            "error": "You said no, so nothing was done.",
            "reason": decision.reason,
            "code": "declined",
            "fix": "Run it again and answer yes if you want it after all.",
        }
    return {
        "ok": False,
        "error": "This needs your permission and nobody could be asked, so nothing was done.",
        "reason": decision.reason,
        "code": "needs_user",
        "fix": "Run it where you can answer a question, or allow risky actions explicitly.",
    }


@contextmanager
def _approved_risk() -> Iterator[None]:
    token = _risk_allowed.set(True)
    try:
        yield
    finally:
        _risk_allowed.reset(token)


@contextmanager
def _with_task_confirmer(confirmer: Callable[[str], bool]) -> Iterator[None]:
    token = _task_confirmer.set(confirmer)
    try:
        yield
    finally:
        _task_confirmer.reset(token)


def _failed(error: Exception, **details: Any) -> dict[str, Any]:
    ended = failure(error)
    return {
        "ok": False,
        "error": ended.summary,
        "reason": ended.reason,
        "code": ended.code,
        "fix": ended.fix,
        **details,
    }


def _resolve(
    target: str | None,
    x: int | None = None,
    y: int | None = None,
) -> Point:
    runtime = _get_runtime()
    if target:
        shot = runtime.screen.capture()
        point = runtime.get_grounder().locate(shot, target, runtime.windows.target())
        runtime.bus.emit("point", point=point, target=target, note=point.note)
        if not point.found:
            raise RuntimeError(f"Cannot find {target}")
        return point
    if x is None or y is None:
        raise ValueError("Provide a target or both x and y coordinates")
    return Point(x, y)


def _show_point(point: Point, label: str) -> None:
    runtime = _get_runtime()
    if runtime.overlay is not None:
        runtime.overlay.show_point(point, label)


def screenshot(monitor: int | None = None, max_side: int = 1280) -> dict[str, Any]:
    try:
        shot = _get_runtime().screen.capture(monitor)
        image, _ = downscale(shot.image, max_side)
        return {
            "ok": True,
            "png_base64": png_base64(image),
            "width": image.width,
            "height": image.height,
            "monitor": shot.monitor,
        }
    except Exception as exc:
        return _failed(exc)


def locate(target: str) -> dict[str, Any]:
    try:
        point = _resolve(target)
        return {
            "ok": True,
            "x": point.x,
            "y": point.y,
            "found": point.found,
            "box": point.box,
            "note": point.note,
        }
    except Exception as exc:
        return _failed(exc, found=False)


def click(
    target: str | None = None,
    x: int | None = None,
    y: int | None = None,
    button: str = "left",
    double: bool = False,
) -> dict[str, Any]:
    arguments = {"target": target, "x": x, "y": y, "button": button, "double": double}
    try:
        refusal = _authorize("click", arguments)
        if refusal:
            return refusal
        point = _resolve(target, x, y)
        _show_point(point, "Would click" if _policy(_get_runtime()).dry_run else "Click")
        if not _policy(_get_runtime()).dry_run:
            _get_runtime().get_actuator().click(point.x, point.y, button, double)
        _get_runtime().bus.emit("action", action="click", arguments=arguments, status="done")
        return {"ok": True, "x": point.x, "y": point.y, "button": button, "double": double}
    except Exception as exc:
        return _failed(exc)


def type_text(text: str, target: str | None = None, enter: bool = False) -> dict[str, Any]:
    arguments = {"text": text, "target": target, "enter": enter}
    try:
        refusal = _authorize("type_text", arguments)
        if refusal:
            return refusal
        runtime = _get_runtime()
        if target:
            point = _resolve(target)
            _show_point(point, "Would type here" if _policy(runtime).dry_run else "Type here")
            if not _policy(runtime).dry_run:
                runtime.get_actuator().click(point.x, point.y)
        if not _policy(runtime).dry_run:
            runtime.get_actuator().type_text(text)
            if enter:
                runtime.get_actuator().press_keys(["enter"])
        runtime.bus.emit("action", action="type_text", arguments=arguments, status="done")
        return {"ok": True, "characters": len(text), "enter": enter}
    except Exception as exc:
        return _failed(exc)


def press_keys(keys: list[str]) -> dict[str, Any]:
    arguments = {"keys": keys}
    try:
        refusal = _authorize("press_keys", arguments)
        if refusal:
            return refusal
        if not _policy(_get_runtime()).dry_run:
            _get_runtime().get_actuator().press_keys(keys)
        _get_runtime().bus.emit("action", action="press_keys", arguments=arguments, status="done")
        return {"ok": True, "keys": keys}
    except Exception as exc:
        return _failed(exc)


def scroll(direction: str, amount: int = 5, target: str | None = None) -> dict[str, Any]:
    arguments = {"direction": direction, "amount": amount, "target": target}
    try:
        refusal = _authorize("scroll", arguments)
        if refusal:
            return refusal
        point = _resolve(target) if target else None
        if point:
            _show_point(point, "Scroll")
        if not _policy(_get_runtime()).dry_run:
            _get_runtime().get_actuator().scroll(
                direction,
                amount,
                point.x if point else None,
                point.y if point else None,
            )
        _get_runtime().bus.emit("action", action="scroll", arguments=arguments, status="done")
        return {"ok": True, "direction": direction, "amount": amount}
    except Exception as exc:
        return _failed(exc)


def open(what: str) -> dict[str, Any]:
    arguments = {"what": what}
    try:
        refusal = _authorize("open", arguments)
        if refusal:
            return refusal
        if not _policy(_get_runtime()).dry_run:
            from localdive.actions.apps import open_target

            open_target(what)
        _get_runtime().bus.emit("action", action="open", arguments=arguments, status="done")
        return {"ok": True, "what": what}
    except Exception as exc:
        return _failed(exc)


def point(target: str, note: str = "") -> dict[str, Any]:
    try:
        runtime = _get_runtime()
        found = _resolve(target)
        if runtime.overlay is None:
            raise RuntimeError("The overlay is not running")
        runtime.overlay.show_point(found, note)
        return {"ok": True, "x": found.x, "y": found.y, "note": note}
    except Exception as exc:
        return _failed(exc)


def say(text: str) -> dict[str, Any]:
    try:
        runtime = _get_runtime()
        # The overlay shows the text, also where nothing can speak it.
        silent = runtime.overlay is not None and not runtime.has_voice()
        speaker = None if silent else runtime.tts or runtime.get_voice().speaker()
        runtime.bus.emit("say", text=text)
        if speaker is not None:
            speaker.speak(text)
        return {"ok": True, "text": text, "spoken": speaker is not None}
    except Exception as exc:
        return _failed(exc)


def listen(seconds: float = 8.0) -> dict[str, Any]:
    """Return what the user says, as soon as the sentence is over. Waits seconds for the start."""
    try:
        runtime = _get_runtime()
        if runtime.stt is None or runtime.listener is None:
            transcript = runtime.get_voice().hear(seconds)
        else:
            audio, sample_rate = runtime.listener(seconds)
            transcript = runtime.stt.transcribe(audio, sample_rate)
        runtime.bus.emit("transcript", text=transcript)
        return {"ok": True, "text": transcript, "seconds": seconds}
    except Exception as exc:
        return _failed(exc)


def route(request: str, context: str = "") -> str:
    """Tell what a request wants: act, show, answer or ask. context is the conversation so far.

    It needs no look at the screen, and no model when the request is a plain command. Raises when
    the decision model cannot answer.
    """
    runtime = _get_runtime()
    can_answer = runtime.get_optional_brain() is not None
    return router.route(
        request, context, runtime.get_decider(), runtime.bus, can_answer=can_answer
    )


def run_task(
    goal: str, mode: str = "do", max_steps: int = 25, context: str = ""
) -> dict[str, Any]:
    """Finish a whole request. context is the conversation so far, kept apart from the request."""
    try:
        runtime = _get_runtime()
    except Exception as exc:
        return _failed(exc)
    with logged_run(runtime.bus, goal, runtime.config):
        try:
            result = _loop(runtime, mode).run(goal, mode, max_steps, context)
        except Exception as exc:
            # The loops report how they end. This one could not start.
            result = failure(exc)
            runtime.bus.emit("done", **asdict(result))
    return _answer(result)


def _answer(result: AgentResult) -> dict[str, Any]:
    response: dict[str, Any] = {
        "ok": result.ok,
        "summary": result.summary,
        "steps": result.steps,
        "reason": result.reason,
        "code": result.code,
    }
    if not result.ok:
        response.update(error=result.summary, fix=result.fix)
    return response


def _loop(runtime: Runtime, mode: str) -> AgentLoop | DecisionLoop:
    planner = str(runtime.config.get("planner", "decision"))
    if planner not in {"decision", "llm"}:
        raise ValueError("planner must be 'decision' or 'llm'")
    default_log = Path(user_data_dir("localdive")) / "actions.jsonl"
    common: dict[str, Any] = {
        "overlay": runtime.overlay,
        "confirm": _task_confirmer.get(),
        "tts": runtime.tts,
        "bus": runtime.bus,
        "policy": _policy(runtime),
        "stop": runtime.stop,
        "max_side": int(runtime.config.get("max_side", 1280)),
        "log_path": Path(str(runtime.config.get("action_log") or default_log)),
        "instructions": str(runtime.config.get("instructions", "")),
        "windows": runtime.windows,
    }
    hands = (runtime.screen, runtime.get_grounder(), runtime.get_actuator())
    if planner == "llm" and mode != "auto":
        return AgentLoop(runtime.get_brain(), *hands, **common)
    return DecisionLoop(
        runtime.get_decider(),
        runtime.get_elements(),
        *hands,
        brain=runtime.get_optional_brain(),
        act_min_confidence=float(runtime.config.get("act_min_confidence", 0.6)),
        **common,
    )


def status() -> dict[str, Any]:
    try:
        runtime = _get_runtime()
        return {
            "ok": True,
            "version": __version__,
            "profile": runtime.config.get("profile"),
            "stopped": runtime.stop.stopped,
            "overlay": runtime.overlay is not None,
            "voice": runtime.has_voice(),
        }
    except Exception as exc:
        return _failed(exc)
