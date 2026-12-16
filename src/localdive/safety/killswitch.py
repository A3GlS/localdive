import time
from collections.abc import Callable
from contextlib import suppress
from queue import Empty, SimpleQueue
from threading import Event, Lock, Thread
from typing import TypeVar

from localdive.events import EventBus

T = TypeVar("T")


class StoppedError(RuntimeError):
    pass


class PausedError(RuntimeError):
    """The user took over the mouse or the keyboard. The current step starts again afterwards."""


class KillSwitch:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._event = Event()
        self._free = Event()
        self._free.set()
        self._clock = clock
        self._last_escape: float | None = None
        self._lock = Lock()

    @property
    def stopped(self) -> bool:
        return self._event.is_set()

    @property
    def paused(self) -> bool:
        return not self._free.is_set()

    def stop(self) -> None:
        self._event.set()
        self._free.set()

    def pause(self) -> None:
        """Keep localdive away from the mouse and the keyboard until resume, stop or reset."""
        if not self.stopped:
            self._free.clear()

    def resume(self) -> None:
        self._free.set()

    def reset(self) -> None:
        self._event.clear()
        self._free.set()
        with self._lock:
            self._last_escape = None

    def check(self) -> None:
        """Raise when the user stopped or took over. Never waits: a mouse button may be down."""
        if self.stopped:
            raise StoppedError("Task stopped")
        if self.paused:
            raise PausedError("The user took over")

    def wait(self) -> None:
        """Return when the user is done with a pause. Raise when the task was stopped instead."""
        while self.paused and not self.stopped:
            self._free.wait(0.1)
        if self.stopped:
            raise StoppedError("Task stopped")

    def during(self, call: Callable[[], T]) -> T:
        """Wait for a slow call, such as a model. A stop or a pause ends the wait at once.

        The call itself cannot be taken back. Its late answer is thrown away.
        """
        answers: SimpleQueue[tuple[T | None, BaseException | None]] = SimpleQueue()

        def work() -> None:
            try:
                answers.put((call(), None))
            except BaseException as exc:
                answers.put((None, exc))

        self.check()
        Thread(target=work, name="localdive-call", daemon=True).start()
        while True:
            with suppress(Empty):
                answer, error = answers.get(timeout=0.05)
                self.check()
                if error is not None:
                    raise error
                return answer  # type: ignore[return-value]
            self.check()

    def escape(self) -> bool:
        now = self._clock()
        with self._lock:
            repeated = self._last_escape is not None and now - self._last_escape <= 0.6
            self._last_escape = now
        if repeated:
            self.stop()
        return repeated

    def bind(self, bus: EventBus) -> Callable[[], None]:
        return bus.on("stop", lambda **data: self.stop())
