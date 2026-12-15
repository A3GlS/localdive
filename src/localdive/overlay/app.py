"""Qt adapter for the duplex session event contract."""

from __future__ import annotations

import queue
import signal
import sys
import threading
import time
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import QObject, QTimer, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from localdive.overlay import theme
from localdive.overlay.pill import Pill
from localdive.overlay.pointer import PointerOverlay

EVENT_POLL_MS = 16


@dataclass(frozen=True)
class ScriptEvent:
    """The event shape used by FakeSession and mirrored by session.events.Event."""

    type: str
    data: dict[str, Any]
    ts: float


class FakeEventBus:
    """A small fan-out bus for deterministic overlay development."""

    def __init__(self) -> None:
        self._subscribers: list[queue.SimpleQueue[ScriptEvent]] = []

    def subscribe(self) -> queue.SimpleQueue[ScriptEvent]:
        subscriber: queue.SimpleQueue[ScriptEvent] = queue.SimpleQueue()
        self._subscribers.append(subscriber)
        return subscriber

    def publish(self, event: ScriptEvent) -> None:
        for subscriber in list(self._subscribers):
            subscriber.put(event)


class FakeSession:
    """Scripted DuplexSession used by tests, screenshots, and manual UI work."""

    def __init__(
        self,
        script: Iterable[tuple[int, str, dict[str, Any]]] | None = None,
    ) -> None:
        self.bus = FakeEventBus()
        self.script = list(script or ())
        self.started = False
        self.submitted_text: list[str] = []
        self.cancel_count = 0
        self.mic_muted: list[bool] = []
        self.reply_voice: list[bool] = []
        self.confirm_answers: list[tuple[str, str]] = []
        self.stop_count = 0

    def start(self) -> None:
        self.started = True
        for delay_ms, event_type, data in self.script:
            QTimer.singleShot(
                delay_ms,
                lambda kind=event_type, values=data: self.emit(kind, **values),
            )

    def submit_text(self, text: str) -> None:
        self.submitted_text.append(text)

    def cancel(self) -> None:
        self.cancel_count += 1

    def set_mic_muted(self, muted: bool) -> None:
        self.mic_muted.append(muted)

    def set_reply_voice(self, enabled: bool) -> None:
        self.reply_voice.append(enabled)

    def answer_confirm(self, response_id: str, choice: str) -> None:
        self.confirm_answers.append((response_id, choice))

    def stop(self) -> None:
        self.stop_count += 1

    def emit(self, event_type: str, **data: Any) -> None:
        self.bus.publish(ScriptEvent(event_type, data, time.monotonic()))


class OverlayApp(QObject):
    """Drive the overlay from DuplexSession events on the Qt main thread."""

    def __init__(
        self,
        session: Any,
        *,
        pill: Pill | None = None,
        pointer: PointerOverlay | None = None,
        palette: theme.Palette | None = None,
    ) -> None:
        super().__init__()
        self.session = session
        self.pill = pill or Pill(palette=palette)
        self.pointer = pointer or PointerOverlay(palette=palette)
        self._events = session.bus.subscribe()
        self._started = False
        self._closing = False
        self._session_state = {
            "listening": False,
            "speaking": False,
            "acting": False,
            "mic_muted": False,
            "reply_voice": True,
        }
        self._poll = QTimer(self)
        self._poll.setInterval(EVENT_POLL_MS)
        self._poll.timeout.connect(self._drain_events)
        self._connect_controls()

    def _connect_controls(self) -> None:
        self.pill.text_submitted.connect(self.session.submit_text)
        self.pill.cancel_requested.connect(self.session.cancel)
        self.pill.mic_muted_changed.connect(self.session.set_mic_muted)
        self.pill.reply_voice_changed.connect(self.session.set_reply_voice)
        self.pill.confirm_answered.connect(self.session.answer_confirm)
        self.pill.close_requested.connect(self.close)

    def start(self) -> None:
        if self._started:
            return
        self._started = True
        self._closing = False
        if not self.pointer.layers:
            self.pointer.sync_screens()
        if self.pill._window:
            screen = QGuiApplication.primaryScreen()
            if screen is not None:
                self.pill.place(screen)
        self.pill.show_pill()
        self._poll.start()
        self.session.start()

    @Slot()
    def close(self) -> None:
        if self._closing:
            return
        self._closing = True
        self._started = False
        self._poll.stop()
        self.pointer.hide()
        self.pill.hide()
        self.session.stop()

    @Slot()
    def _drain_events(self) -> None:
        while True:
            try:
                event = self._events.get_nowait()
            except queue.Empty:
                return
            self._dispatch(str(event.type), dict(event.data))

    def _dispatch(self, event_type: str, data: dict[str, Any]) -> None:
        if event_type == "session.state":
            self._session_state.update(
                {key: bool(data.get(key, value)) for key, value in self._session_state.items()}
            )
            self.pill.set_session_state(**self._session_state)
        elif event_type == "input_audio.level":
            self.pill.set_audio_level(float(data.get("rms", 0.0)))
        elif event_type == "input_audio.speech_started":
            self.pill.set_state("listening")
        elif event_type == "transcript.partial":
            self.pill.set_transcript(str(data.get("text", "")), final=False)
        elif event_type in {"transcript.final", "input_text"}:
            self.pill.set_transcript(str(data.get("text", "")), final=True)
        elif event_type == "response.created":
            self.pill.begin_response(
                str(data.get("response_id", "")),
                str(data.get("route", "answer")),
            )
        elif event_type == "response.text.delta":
            self.pill.append_response_text(str(data.get("delta", "")))
        elif event_type == "response.text.done":
            self.pill.finish_response_text(str(data.get("text", "")))
        elif event_type == "response.audio.started":
            self.pill.set_state("speaking")
        elif event_type == "response.audio.stopped":
            self._restore_state()
        elif event_type == "computer.commands":
            self.pill.set_actions(list(data.get("commands") or []))
        elif event_type == "computer.command.results":
            self.pill.set_action_results(list(data.get("results") or []))
        elif event_type == "pointer.show":
            self.pointer.show_point(
                int(data.get("x", 0)),
                int(data.get("y", 0)),
                str(data.get("label", "")),
            )
        elif event_type == "pointer.hide":
            self.pointer.hide()
        elif event_type == "confirm.request":
            self.pill.show_confirm(
                str(data.get("response_id", "")),
                str(data.get("prompt", "")),
                [str(option) for option in data.get("options") or ["Allow", "Deny"]],
            )
        elif event_type == "response.done":
            status = str(data.get("status", "completed"))
            self.pill.finish_response(status)
            if status != "failed":
                self._restore_state()
        elif event_type == "error":
            self.pill.set_state("error")
            if not self.pill.reply.isVisible():
                self.pill.begin_response("error", "error")
            self.pill.finish_response_text(str(data.get("message", "Unknown error")))
            self.pill.finish_response("failed")

    def _restore_state(self) -> None:
        self.pill.set_session_state(**self._session_state)


def _set_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass


def run_up(session: Any) -> int:
    """Run one duplex session with the floating overlay on the Qt main thread."""
    _set_dpi_awareness()
    app = QApplication.instance() or QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("localdive")
    overlay = OverlayApp(session)
    overlay.start()
    quit_requested = threading.Event()

    def on_sigint(signum: int, frame: Any) -> None:
        quit_requested.set()

    signal.signal(signal.SIGINT, on_sigint)
    keepalive = QTimer()
    keepalive.setInterval(200)
    keepalive.timeout.connect(lambda: app.quit() if quit_requested.is_set() else None)
    keepalive.start()
    try:
        return int(app.exec())
    finally:
        keepalive.stop()
        overlay.close()
