from __future__ import annotations

import threading
from types import SimpleNamespace

import pytest

from localdive import api
from localdive.config import profile_config
from localdive.events import EventBus
from localdive.safety.killswitch import KillSwitch, PausedError
from localdive.safety.takeover import TakeoverWatcher


class FakeClock:
    def __init__(self, start: float = 100.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class FakeCursor:
    def __init__(self, x: int = 500, y: int = 500) -> None:
        self.pos = (x, y)
        self.fail = False

    def __call__(self) -> tuple[int, int]:
        if self.fail:
            raise OSError("secure desktop")
        return self.pos


class FakeActuatorState:
    def __init__(self) -> None:
        self.last_input = 0.0
        self.pointer: tuple[int, int] | None = None


def test_small_jitter_does_not_pause_but_deliberate_move_pauses_and_resumes() -> None:
    clock = FakeClock()
    cursor = FakeCursor(500, 500)
    stop = KillSwitch(clock=clock)
    bus = EventBus()
    events: list[bool] = []
    bus.on("takeover", lambda active, **_: events.append(active))

    watcher = TakeoverWatcher(stop, cursor, bus=bus, clock=clock)
    assert watcher.poll_once() is False

    # Small optical jitter (< 24 px) does not trigger takeover.
    clock.advance(0.05)
    cursor.pos = (504, 502)
    assert watcher.poll_once() is False
    assert not stop.paused

    # Slow deliberate movement accumulates past move_threshold relative to the anchor.
    clock.advance(0.05)
    cursor.pos = (518, 504)
    assert watcher.poll_once() is False
    clock.advance(0.05)
    cursor.pos = (530, 504)
    assert watcher.poll_once() is True
    assert stop.paused
    assert events == [True]
    with pytest.raises(PausedError):
        stop.check()

    # Continued user motion resets the stillness timer.
    clock.advance(1.0)
    cursor.pos = (600, 520)
    assert watcher.poll_once() is True
    assert stop.paused

    # Not yet still for resume_after (1.5 s).
    clock.advance(1.4)
    assert watcher.poll_once() is True
    assert stop.paused

    # Once still for >= 1.5 s, takeover releases and KillSwitch resumes.
    clock.advance(0.15)
    assert watcher.poll_once() is False
    assert not stop.paused
    assert events == [True, False]


def test_synthetic_actuator_moves_are_ignored_unless_user_yanks_cursor() -> None:
    clock = FakeClock()
    cursor = FakeCursor(100, 100)
    actuator = FakeActuatorState()
    stop = KillSwitch(clock=clock)
    watcher = TakeoverWatcher(stop, cursor, actuator=actuator, clock=clock)
    assert watcher.poll_once() is False

    # Actuator glides smoothly from (100, 100) to (400, 400): must not pause.
    for x, y in ((200, 200), (300, 300), (400, 400)):
        clock.advance(0.02)
        actuator.last_input = clock.now
        actuator.pointer = (x, y)
        cursor.pos = (x, y)
        assert watcher.poll_once() is False
        assert not stop.paused

    # User yanks mouse far away from actuator.pointer even during the synthetic grace window.
    clock.advance(0.02)
    cursor.pos = (480, 400)
    assert watcher.poll_once() is True
    assert stop.paused


def test_position_errors_and_external_stop_are_handled_cleanly() -> None:
    clock = FakeClock()
    cursor = FakeCursor(200, 200)
    stop = KillSwitch(clock=clock)
    bus = EventBus()
    events: list[bool] = []
    bus.on("takeover", lambda active, **_: events.append(active))

    watcher = TakeoverWatcher(stop, cursor, bus=bus, clock=clock)
    watcher.poll_once()

    cursor.fail = True
    clock.advance(0.05)
    assert watcher.poll_once() is False
    assert not stop.paused

    cursor.fail = False
    cursor.pos = (260, 200)
    clock.advance(0.05)
    assert watcher.poll_once() is True
    assert stop.paused

    stop.stop()
    assert watcher.poll_once() is False
    assert events == [True, False]


def test_context_manager_polls_in_background_and_resumes_on_exit() -> None:
    cursor = FakeCursor(300, 300)
    stop = KillSwitch()
    bus = EventBus()
    paused = threading.Event()
    bus.on("takeover", lambda active, **_: paused.set() if active else None)

    with TakeoverWatcher(
        stop,
        cursor,
        bus=bus,
        poll_interval=0.01,
        resume_after=10.0,
    ):
        cursor.pos = (420, 300)
        assert paused.wait(1.0)
        assert stop.paused

    # Exiting the context manager must not leave the KillSwitch paused for the next task.
    assert not stop.paused


def test_api_watch_takeover_respects_config_mode_and_dry_run() -> None:
    cfg = profile_config("tiny")
    assert cfg["takeover"] is True

    cursor = FakeCursor(100, 100)
    actuator = SimpleNamespace(
        last_input=0.0,
        pointer=None,
        backend=SimpleNamespace(position=cursor),
    )

    rt = api.Runtime(cfg, actuator=actuator)  # type: ignore[arg-type]
    watcher = api._watch_takeover(rt, "do")
    assert isinstance(watcher, TakeoverWatcher)

    # Disabled in show mode, dry_run, or when takeover = False.
    assert not isinstance(api._watch_takeover(rt, "show"), TakeoverWatcher)
    rt.config["dry_run"] = True
    assert not isinstance(api._watch_takeover(rt, "do"), TakeoverWatcher)
    rt.config["dry_run"] = False
    rt.config["takeover"] = False
    assert not isinstance(api._watch_takeover(rt, "do"), TakeoverWatcher)

    # Disabled when a fake actuator has no backend.position.
    rt_fake = api.Runtime(profile_config("tiny"), actuator=SimpleNamespace())  # type: ignore[arg-type]
    assert not isinstance(api._watch_takeover(rt_fake, "do"), TakeoverWatcher)

    # Disabled gracefully if reading the cursor position raises (e.g. headless CI).
    cursor.fail = True
    rt_headless = api.Runtime(profile_config("tiny"), actuator=actuator)  # type: ignore[arg-type]
    assert not isinstance(api._watch_takeover(rt_headless, "do"), TakeoverWatcher)
