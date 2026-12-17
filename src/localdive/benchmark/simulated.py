"""Exercise the duplex session with in-memory audio and backend components."""

from __future__ import annotations

import queue
import threading
import time
from collections.abc import Callable, Iterable
from typing import Any

from localdive.benchmark.duplex import PHASES, Stamp, report, result, stamp
from localdive.session.duplex import DuplexSession
from localdive.session.events import Event


class _Listener:
    def __init__(self, callback):
        self.callback = callback

    def hold(self, active):
        pass

    def mute(self, muted):
        pass

    def close(self):
        pass

    def say(self, text):
        self.callback("start", 0.1)
        self.callback("final", text)


class _Speaker:
    def __init__(self):
        self.stopped = threading.Event()

    def speak(self, sentences):
        for _ in sentences:
            self.stopped.wait(5)

    def stop(self):
        self.stopped.set()


class _Voice:
    def __init__(self):
        self.ready = threading.Event()
        self.input = _Listener(lambda *_: None)
        self.output = _Speaker()

    def missing(self, parts):
        return []

    def require(self, parts):
        pass

    def listener(self, on_event, on_model, hands_free):
        self.input = _Listener(on_event)
        self.ready.set()
        return self.input

    def speaker(self, on_model):
        return self.output


class _Backend:
    def __init__(self, phase: str) -> None:
        self.phase = phase

    def preload(self, on_model):
        pass

    def route(self, text, turns) -> str:
        return "act" if self.phase == "action" else "answer"

    def run(
        self,
        text: str,
        route: str,
        turns,
        emit: Callable[[str, dict[str, Any]], None],
        confirm: Callable[[str, list[str]], str],
        cancelled: threading.Event,
    ) -> dict[str, Any]:
        emit("command", {"id": "c", "kind": "click", "label": "Simulated click"})
        emit("result", {"id": "c", "ok": True})
        return {"ok": True, "summary": "Done"}

    def answer(self, text, route, turns, cancelled) -> Iterable[str]:
        return iter(("A simulated response.",))

    def cancel(self) -> None:
        pass


def _attempt(phase: str, timeout: float = 5) -> dict[str, Any]:
    voice = _Voice()
    session = DuplexSession(
        backend=_Backend(phase),
        voice=voice,
        listen_mode="always",
        reply_voice=phase == "interrupt",
        barge_in="always",
    )
    subscriber: queue.SimpleQueue[Event] = session.bus.subscribe()
    events: list[Stamp] = []
    deadline = time.monotonic() + timeout
    session.start()
    try:
        if not voice.ready.wait(timeout):
            return result(phase, events, "timeout")
        voice.input.say("Benchmark request")
        while (remaining := deadline - time.monotonic()) > 0:
            try:
                event = subscriber.get(timeout=remaining)
            except queue.Empty:
                break
            if (entry := stamp(event)) is None:
                continue
            events.append(entry)
            if entry.type == "error" or entry.failed:
                return result(phase, events, "failed")
            if entry.type == "response.created" and entry.route != (
                "act" if phase == "action" else "answer"
            ):
                return result(phase, events, "failed")
            if phase == "interrupt" and entry.type == "response.audio.started":
                voice.input.say("stop")
            if phase == "interrupt" and entry.type == "response.audio.stopped":
                return result(phase, events, "completed" if entry.interrupted else "failed")
            if phase == "action" and entry.type == "computer.command.results":
                return result(phase, events, "completed")
            if entry.type == "response.done" and phase != "interrupt":
                return result(phase, events, "completed" if phase == "answer" else "failed")
        return result(phase, events, "timeout")
    finally:
        session.stop()


def run(warmup: int, runs: int) -> dict[str, Any]:
    def cycles(count: int) -> list[dict[str, Any]]:
        return [_attempt(phase) for _ in range(count) for phase in PHASES]

    return report("fake", cycles(warmup), cycles(runs))
