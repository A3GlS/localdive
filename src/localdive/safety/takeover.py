"""Detect when the user takes over the mouse during a task and pause until they finish.

Uses lightweight cursor-position polling rather than global keyboard or mouse hooks, so it needs
no keylogging permissions and works identically across Windows, macOS and Linux. Synthetic moves
from ``PynputActuator`` are ignored through its ``last_input`` timestamp and ``pointer`` target.
"""

from __future__ import annotations

import math
import threading
import time
from collections.abc import Callable
from typing import Any

from localdive.events import EventBus
from localdive.safety.killswitch import KillSwitch

POLL_INTERVAL = 0.05
"""Seconds between cursor-position checks while a task runs."""

MOVE_THRESHOLD = 24.0
"""Pixels of cursor movement outside localdive's own input required to pause."""

YANK_THRESHOLD = 60.0
"""Pixels away from localdive's target that pause immediately even mid-glide."""

GRACE_SECONDS = 0.15
"""Seconds after ``actuator.last_input`` during which moves near ``pointer`` are ignored."""

RESUME_AFTER = 1.5
"""Seconds of cursor stillness before the paused task resumes automatically."""

STILL_THRESHOLD = 4.0
"""Pixels of movement that keep the task paused while the user is still active."""


def _distance(a: tuple[int, int], b: tuple[int, int]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


class TakeoverWatcher:
    """Pause a ``KillSwitch`` when human mouse movement is detected, then resume once still."""

    def __init__(
        self,
        stop: KillSwitch,
        position: Callable[[], tuple[int, int]],
        *,
        actuator: Any | None = None,
        bus: EventBus | None = None,
        clock: Callable[[], float] = time.monotonic,
        poll_interval: float = POLL_INTERVAL,
        move_threshold: float = MOVE_THRESHOLD,
        yank_threshold: float = YANK_THRESHOLD,
        grace_seconds: float = GRACE_SECONDS,
        resume_after: float = RESUME_AFTER,
        still_threshold: float = STILL_THRESHOLD,
    ) -> None:
        self._stop = stop
        self._position = position
        self._actuator = actuator
        self._bus = bus
        self._clock = clock
        self.poll_interval = poll_interval
        self.move_threshold = move_threshold
        self.yank_threshold = yank_threshold
        self.grace_seconds = grace_seconds
        self.resume_after = resume_after
        self.still_threshold = still_threshold

        self._anchor: tuple[int, int] | None = None
        self._paused_by_me = False
        self._last_human = 0.0
        self._done = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def active(self) -> bool:
        """Whether the watcher is currently holding a human-takeover pause."""
        return self._paused_by_me and self._stop.paused

    def poll_once(self) -> bool:
        """Read the cursor once and update pause state (deterministic with a fake clock)."""
        if self._stop.stopped:
            if self._paused_by_me:
                self._paused_by_me = False
                self._emit(False)
            return False

        pos = self._read_position()
        if pos is None:
            return self.active

        now = self._clock()
        if self._anchor is None:
            self._anchor = pos
            return False

        if self._paused_by_me:
            if not self._stop.paused:
                self._paused_by_me = False
                self._anchor = pos
                self._emit(False)
                return False
            if _distance(pos, self._anchor) >= self.still_threshold:
                self._anchor = pos
                self._last_human = now
            elif now - self._last_human >= self.resume_after:
                self._resume(pos)
            return self.active

        last_input = float(getattr(self._actuator, "last_input", 0.0) or 0.0)
        pointer = getattr(self._actuator, "pointer", None)
        synthetic = last_input > 0.0 and (now - last_input) <= self.grace_seconds
        if synthetic:
            if pointer is not None and _distance(pos, pointer) >= self.yank_threshold:
                self._pause(now, pos)
            else:
                self._anchor = pos
            return self.active

        if _distance(pos, self._anchor) >= self.move_threshold:
            self._pause(now, pos)
        return self.active

    def start(self) -> TakeoverWatcher:
        if self._thread is not None:
            return self
        self._done.clear()
        # Capture the starting cursor position synchronously before the task sends input.
        self.poll_once()
        self._thread = threading.Thread(
            target=self._run,
            name="localdive-takeover",
            daemon=True,
        )
        self._thread.start()
        return self

    def close(self) -> None:
        self._done.set()
        thread = self._thread
        self._thread = None
        if thread is not None and thread.is_alive():
            thread.join(timeout=0.5)
        if self._paused_by_me:
            self._resume(self._anchor)

    def __enter__(self) -> TakeoverWatcher:
        return self.start()

    def __exit__(self, *args: object) -> None:
        self.close()

    def _run(self) -> None:
        while not self._done.wait(self.poll_interval):
            self.poll_once()

    def _read_position(self) -> tuple[int, int] | None:
        try:
            x, y = self._position()
            return round(x), round(y)
        except Exception:
            return None

    def _pause(self, now: float, pos: tuple[int, int]) -> None:
        self._anchor = pos
        self._last_human = now
        self._paused_by_me = True
        self._stop.pause()
        self._emit(True)

    def _resume(self, pos: tuple[int, int] | None) -> None:
        if pos is not None:
            self._anchor = pos
        self._paused_by_me = False
        self._stop.resume()
        self._emit(False)

    def _emit(self, active: bool) -> None:
        if self._bus is not None:
            self._bus.emit("takeover", active=active)
