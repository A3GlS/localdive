"""Qt adapter for the duplex session event contract."""

from __future__ import annotations

import logging
import queue
import signal
import sys
import threading
import time
from collections.abc import Callable, Iterable
from contextlib import suppress
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import QObject, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from localdive.hotkeys import DOUBLE_TAP_SECONDS, GlobalHotkeys
from localdive.interfaces import Point
from localdive.overlay import strings, theme
from localdive.overlay.pill import Pill
from localdive.overlay.pointer import PointerOverlay

EVENT_POLL_MS = 16
GLIDE_POLL_MS = 8
IDLE_COLLAPSE_MS = 2500

log = logging.getLogger("localdive.overlay")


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
        self.shortcuts: list[tuple[dict[str, Any], list[Any]]] = []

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

    def set_shortcuts(self, shortcuts: dict[str, Any], problems: list[Any]) -> None:
        self.shortcuts.append((dict(shortcuts), list(problems)))
        self.emit("shortcuts", **shortcuts)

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


def _tray_icon(palette: theme.Palette) -> QIcon:
    pixmap = QPixmap(32, 32)
    pixmap.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(theme.rgba(palette.text, 90))
    painter.setBrush(palette.panel_opaque)
    painter.drawEllipse(3, 3, 26, 26)
    painter.setPen(theme.rgba(palette.listening, 80))
    painter.setBrush(palette.listening)
    painter.drawEllipse(12, 12, 8, 8)
    painter.end()
    return QIcon(pixmap)


class TrayController(QObject):
    """Resident controls shared by system tray and menu bar implementations."""

    def __init__(
        self,
        palette: theme.Palette,
        *,
        locale: str,
        show_bar: Callable[[], None],
        open_model_settings: Callable[[], None],
        set_mic_muted: Callable[[bool], None],
        set_reply_voice: Callable[[bool], None],
        set_autostart: Callable[[bool], None],
        quit_app: Callable[[], None],
        autostart_enabled: bool,
        autostart_available: bool,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.locale = strings.resolve_locale(locale)
        self.icon: QSystemTrayIcon | None = None
        self.menu = QMenu()
        self.menu.setLayoutDirection(strings.layout_direction(self.locale))
        self.show_action = self.menu.addAction(strings.text(self.locale, "show_bar"))
        self.settings_action = self.menu.addAction(
            strings.text(self.locale, "settings_models")
        )
        self.mute_action = self.menu.addAction(
            strings.text(self.locale, "mute_microphone")
        )
        self.mute_action.setCheckable(True)
        self.voice_action = self.menu.addAction(strings.text(self.locale, "voice_replies"))
        self.voice_action.setCheckable(True)
        self.voice_action.setChecked(True)
        self.autostart_action = self.menu.addAction(
            strings.text(self.locale, "start_at_login")
        )
        self.autostart_action.setCheckable(True)
        self.autostart_action.setChecked(autostart_enabled)
        self.autostart_action.setEnabled(autostart_available)
        self.menu.addSeparator()
        self.quit_action = self.menu.addAction(strings.text(self.locale, "quit"))

        self.show_action.triggered.connect(show_bar)
        self.settings_action.triggered.connect(open_model_settings)
        self.mute_action.triggered.connect(set_mic_muted)
        self.voice_action.triggered.connect(set_reply_voice)
        self.autostart_action.triggered.connect(set_autostart)
        self.quit_action.triggered.connect(quit_app)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.icon = QSystemTrayIcon(_tray_icon(palette), self)
            self.icon.setToolTip(strings.PRODUCT_NAME)
            self.icon.setContextMenu(self.menu)
            self.icon.activated.connect(
                lambda reason: show_bar()
                if reason
                in {
                    QSystemTrayIcon.ActivationReason.Trigger,
                    QSystemTrayIcon.ActivationReason.DoubleClick,
                }
                else None
            )

    def show(self) -> None:
        if self.icon is not None:
            self.icon.show()

    def hide(self) -> None:
        if self.icon is not None:
            self.icon.hide()

    def close(self) -> None:
        if self.icon is not None:
            self.icon.setContextMenu(None)
            self.icon.hide()
            self.icon.deleteLater()
            self.icon = None
        self.menu.close()
        self.menu.deleteLater()

    def sync(self, *, mic_muted: bool, reply_voice: bool) -> None:
        self.mute_action.setChecked(mic_muted)
        self.voice_action.setChecked(reply_voice)

    def set_show_shortcut(self, shortcut: str) -> str:
        label = strings.text(self.locale, "show_localdive")
        if shortcut:
            label = f"{label} ({'+'.join(part.title() for part in shortcut.split('+'))})"
        self.show_action.setToolTip(label)
        if self.icon is not None:
            self.icon.setToolTip(label)
        return label


class _GlideState:
    """Thread-safe glide queue and lifecycle state decoupled from the QObject."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.closed = False
        self.pending: queue.SimpleQueue[tuple[int, int, threading.Event]] = queue.SimpleQueue()
        self.active_arrival: threading.Event | None = None

    def close(self) -> None:
        with self.lock:
            self.closed = True
            active = self.active_arrival
            self.active_arrival = None
        if active is not None:
            active.set()
        while True:
            try:
                _, _, arrived = self.pending.get_nowait()
            except queue.Empty:
                return
            arrived.set()


class SessionOverlay(QObject):
    """The overlay handle that the resident session gives to the agent's worker thread.

    Rings, statuses and questions already travel by session events, so the rest of the
    Overlay protocol has nothing to do here. The ghost glide is added: the worker asks for
    it, the Qt thread moves the ghost, and the worker returns once the ghost arrived, at
    the latest after a bound.
    """

    def __init__(self, pointer: PointerOverlay, parent: QObject) -> None:
        super().__init__(parent)
        self._pointer = pointer
        self._state = _GlideState()
        self._active_layer: Any = None
        # Drain glide requests on the Qt thread via QTimer (matching OverlayApp._poll) so
        # non-Qt worker threads never emit Qt signals or touch QObject internals across
        # threads — avoiding Windows PySide6 access violations and teardown races.
        self._poll = QTimer(self)
        self._poll.setInterval(GLIDE_POLL_MS)
        self._poll.timeout.connect(self._drain_glides)
        self._poll.start()
        state = self._state
        self.destroyed.connect(lambda *_args: state.close())

    # The worker thread sees the Overlay protocol.

    def show_point(self, point: Point, label: str = "") -> None:
        """Rings travel by pointer.show session events."""

    def show_box(self, box: tuple[int, int, int, int], label: str = "") -> None:
        """Boxes travel by pointer.show session events."""

    def clear(self) -> None:
        """Marks go away with the pointer.hide session event."""

    def set_status(self, status: str) -> None:
        """The bar shows the session state events."""

    def ask_confirm(self, prompt: str) -> bool:
        """Questions travel by confirm.request session events. Never reached."""
        return False

    def glide_to(self, point: Point) -> None:
        arrived = threading.Event()
        with self._state.lock:
            if self._state.closed:
                return
            self._state.pending.put((point.x, point.y, arrived))
        arrived.wait(theme.GHOST_GLIDE_MS / 1000 + 0.5)

    def close(self) -> None:
        """Stop accepting glides and wake any worker waiting on an arrival."""
        self._state.close()

    # The Qt thread moves the ghost.

    @Slot()
    def _drain_glides(self) -> None:
        if self._state.closed:
            self._poll.stop()
        batch: list[tuple[int, int, threading.Event]] = []
        while True:
            try:
                batch.append(self._state.pending.get_nowait())
            except queue.Empty:
                break
        if not batch:
            return
        if self._state.closed:
            for _, _, arrived in batch:
                arrived.set()
            return
        # Earlier requests in the same burst are already superseded; wake them at once.
        for _, _, superseded in batch[:-1]:
            superseded.set()
        x, y, arrived = batch[-1]
        self._finish_arrival()
        layer = self._pointer.glide_to(x, y)
        if layer is None or layer._glide is None:
            arrived.set()
            return
        # The layers live for the whole session: keep one QObject-to-QObject connection per
        # layer instead of registering a new Python callable on every glide.
        with suppress(RuntimeError):
            layer.glide_finished.connect(
                self._on_glide_finished, Qt.ConnectionType.UniqueConnection
            )
        with self._state.lock:
            if self._state.closed:
                closed = True
            else:
                self._state.active_arrival = arrived
                self._active_layer = layer
                closed = False
        if closed:
            arrived.set()

    @Slot()
    def _on_glide_finished(self) -> None:
        if self._active_layer is None or self.sender() is not self._active_layer:
            return
        self._finish_arrival()

    def _finish_arrival(self) -> None:
        self._active_layer = None
        with self._state.lock:
            active = self._state.active_arrival
            self._state.active_arrival = None
        if active is not None:
            active.set()


class OverlayApp(QObject):
    """Drive the overlay from DuplexSession events on the Qt main thread."""

    _toggle_requested = Signal()
    _cancel_requested = Signal()
    _show_requested = Signal()
    _quit_requested = Signal()

    def __init__(
        self,
        session: Any,
        *,
        pill: Pill | None = None,
        pointer: PointerOverlay | None = None,
        palette: theme.Palette | None = None,
        autostart: Any | None = None,
        application_bus: Any | None = None,
        hotkey_settings: dict[str, Any] | None = None,
        hotkeys_factory: Callable[[Callable[[], None], Callable[[], None]], Any] | None = None,
        locale: str | None = None,
    ) -> None:
        super().__init__()
        self.session = session
        selected = str(locale or "").strip()
        if selected and selected.casefold() not in {"auto", "multi", "multilingual"}:
            self.locale = strings.resolve_locale(selected)
        else:
            self.locale = strings.system_locale()
        self.pill = pill or Pill(palette=palette)
        self.pill.set_locale(self.locale)
        self.pointer = pointer or PointerOverlay(palette=palette)
        self.pointer.set_layout_direction(strings.layout_direction(self.locale))
        self._autostart = autostart
        self._application_bus = application_bus
        self._unsubscribers: list[Callable[[], None]] = []
        self._hotkey_settings = dict(hotkey_settings or {})
        self._hotkeys_factory = hotkeys_factory
        self.hotkeys: Any | None = None
        self._hotkey_stop: threading.Event | None = None
        self._hotkey_results: queue.SimpleQueue[tuple[Any, Any, Any, Exception | None]] = (
            queue.SimpleQueue()
        )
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
        self._idle_timer = QTimer(self)
        self._idle_timer.setSingleShot(True)
        self._idle_timer.setInterval(IDLE_COLLAPSE_MS)
        self._idle_timer.timeout.connect(self._fold_when_unused)
        self.tray = TrayController(
            self.pill._p,
            locale=self.locale,
            show_bar=self.show_bar,
            open_model_settings=self._open_model_settings,
            set_mic_muted=self._set_mic_muted,
            set_reply_voice=self._set_reply_voice,
            set_autostart=self._set_autostart,
            quit_app=self.quit,
            autostart_enabled=self._autostart_enabled(),
            autostart_available=autostart is not None,
            parent=self,
        )
        self._toggle_requested.connect(self.toggle_bar)
        self._cancel_requested.connect(self.session.cancel)
        self._show_requested.connect(self.show_bar)
        self._quit_requested.connect(self.quit)
        self._connect_controls()

    def _open_model_settings(self) -> None:
        from localdive.overlay.model_settings import ModelCheckDialog, ModelSettingsDialog

        try:
            dialog = ModelSettingsDialog(self.locale, self.pill)
        except (OSError, ValueError) as error:
            QMessageBox.warning(
                self.pill,
                strings.text(self.locale, "settings_models"),
                str(error),
            )
            return
        dialog.exec()
        if dialog.quick_check_requested:
            ModelCheckDialog(self.locale, self.pill).exec()

    def _connect_controls(self) -> None:
        self.pill.text_submitted.connect(self._submit_text)
        self.pill.text_edited.connect(self._schedule_idle)
        self.pill.settings_requested.connect(self._open_model_settings)
        self.pill.cancel_requested.connect(self.session.cancel)
        self.pill.mic_muted_changed.connect(self._set_mic_muted)
        self.pill.reply_voice_changed.connect(self._set_reply_voice)
        self.pill.confirm_answered.connect(self.session.answer_confirm)
        self.pill.close_requested.connect(self.hide_bar)

    def start(self) -> None:
        if self._started:
            return
        self._started = True
        self._closing = False
        if self._application_bus is not None:
            self._unsubscribers = [
                self._application_bus.on(
                    "instance.show", lambda **_: self._show_requested.emit()
                ),
                self._application_bus.on(
                    "instance.stop", lambda **_: self._quit_requested.emit()
                ),
            ]
        if not self.pointer.layers:
            self.pointer.sync_screens()
        self.pill.place(QGuiApplication.primaryScreen())
        self.pill.show_pill()
        self.tray.show()
        self._poll.start()
        self.session.start()
        self._start_hotkeys()
        self._schedule_idle()

    @Slot()
    def close(self) -> None:
        if self._closing:
            return
        self._closing = True
        self._started = False
        self._poll.stop()
        self._idle_timer.stop()
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        self._unsubscribers.clear()
        for child in self.findChildren(SessionOverlay):
            child.close()
        self.pointer.hide()
        self.pill.hide()
        self.tray.close()
        if self._hotkey_stop is not None:
            self._hotkey_stop.set()
        if self.hotkeys is not None:
            self.hotkeys.stop()
            self.hotkeys = None
        self.session.stop()

    @Slot()
    def quit(self) -> None:
        self.close()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    @Slot()
    def show_bar(self) -> None:
        self._idle_timer.stop()
        self.pill.show_pill()
        self.pill.expand_from_orb(focus=True)

    @Slot()
    def hide_bar(self) -> None:
        self.pill.hide()

    @Slot()
    def toggle_bar(self) -> None:
        if self.pill.isVisible() and not self.pill.is_collapsed:
            self.hide_bar()
        else:
            self.show_bar()

    def _submit_text(self, text: str) -> None:
        self._wake()
        self.session.submit_text(text)

    def _set_mic_muted(self, muted: bool) -> None:
        self.pill._mic.setChecked(muted)
        self.tray.sync(mic_muted=muted, reply_voice=self.pill._voice.isChecked())
        self.session.set_mic_muted(muted)

    def _set_reply_voice(self, enabled: bool) -> None:
        self.pill._voice.setChecked(enabled)
        self.pill._update_voice_icon()
        self.tray.sync(mic_muted=self.pill._mic.isChecked(), reply_voice=enabled)
        self.session.set_reply_voice(enabled)

    def _autostart_enabled(self) -> bool:
        if self._autostart is None:
            return False
        try:
            value = self._autostart.status()
        except Exception:
            return False
        return value is True or str(value).lower() in {"enabled", "true", "on"}

    def _set_autostart(self, enabled: bool) -> None:
        if self._autostart is None:
            self.tray.autostart_action.setChecked(False)
            return
        try:
            if enabled:
                self._autostart.enable()
            else:
                self._autostart.disable()
        except Exception as exc:
            log.error("could not change autostart: %s", exc)
            self.tray.autostart_action.setChecked(not enabled)

    def _start_hotkeys(self) -> None:
        if self._hotkeys_factory is not None:
            hotkeys = self._hotkeys_factory(
                self._toggle_requested.emit,
                self._cancel_requested.emit,
            )
        else:
            defaults = GlobalHotkeys.defaults()
            stop_parts = str(
                self._hotkey_settings.get("stop", defaults["stop"])
            ).split()
            hotkeys = GlobalHotkeys(
                ptt=str(
                    self._hotkey_settings.get("push_to_talk", defaults["ptt"])
                ),
                textbox=str(
                    self._hotkey_settings.get("text_box", defaults["textbox"])
                ),
                stop=stop_parts[0] if stop_parts else defaults["stop"],
                double_tap=float(
                    self._hotkey_settings.get(
                        "double_tap_ms", DOUBLE_TAP_SECONDS * 1000
                    )
                )
                / 1000.0,
                on_ptt_press=getattr(self.session, "press", None),
                on_ptt_release=getattr(self.session, "release", None),
                on_textbox=self._toggle_requested.emit,
                on_stop=self._cancel_requested.emit,
            )
        self.hotkeys = hotkeys
        stop_requested = threading.Event()
        self._hotkey_stop = stop_requested
        results = self._hotkey_results

        def start() -> None:
            try:
                news = hotkeys.start()
                active = hotkeys.active
                if stop_requested.is_set():
                    hotkeys.stop()
                else:
                    results.put((hotkeys, active, news, None))
            except Exception as exc:
                if not stop_requested.is_set():
                    results.put((hotkeys, None, None, exc))

        threading.Thread(target=start, name="localdive-hotkeys", daemon=True).start()

    def _wake(self) -> None:
        self._idle_timer.stop()
        if not self.pill.isVisible():
            self.pill.show_pill()
        self.pill.expand_from_orb()

    def _schedule_idle(self) -> None:
        if self.pill.isVisible():
            self._idle_timer.start()

    def _fold_when_unused(self) -> None:
        if self.pill.in_use:
            self._idle_timer.start()
        else:
            self.pill.collapse_to_orb()

    @Slot()
    def _drain_events(self) -> None:
        self._drain_hotkey_results()
        while True:
            try:
                event = self._events.get_nowait()
            except queue.Empty:
                return
            self._dispatch(str(event.type), dict(event.data))

    def _drain_hotkey_results(self) -> None:
        while True:
            try:
                hotkeys, active, news, error = self._hotkey_results.get_nowait()
            except queue.Empty:
                return
            if self._closing or hotkeys is not self.hotkeys:
                continue
            if error is not None:
                log.error("global hotkeys are unavailable: %s", error)
                continue
            self.session.set_shortcuts(active, news)

    def _dispatch(self, event_type: str, data: dict[str, Any]) -> None:
        if event_type == "session.state":
            self._session_state.update(
                {key: bool(data.get(key, value)) for key, value in self._session_state.items()}
            )
            self.pill.set_session_state(**self._session_state)
            self.tray.sync(
                mic_muted=self._session_state["mic_muted"],
                reply_voice=self._session_state["reply_voice"],
            )
            if self._session_state["speaking"] or self._session_state["acting"]:
                self._wake()
            else:
                self._schedule_idle()
        elif event_type == "notice":
            message = str(data.get("message", ""))
            if message:
                self._wake()
                self.pill.set_notice(message)
        elif event_type == "input_audio.level":
            self.pill.set_audio_level(float(data.get("rms", 0.0)))
        elif event_type == "shortcuts":
            label = self.tray.set_show_shortcut(str(data.get("text_box", "")))
            self.pill._orb.setToolTip(label)
        elif event_type == "input_audio.speech_started":
            self._wake()
            self.pill.set_state("listening")
        elif event_type == "input_audio.speech_stopped":
            self._schedule_idle()
        elif event_type == "transcript.partial":
            self._wake()
            self.pill.set_transcript(str(data.get("text", "")), final=False)
        elif event_type in {"transcript.final", "input_text"}:
            self._wake()
            self.pill.set_transcript(str(data.get("text", "")), final=True)
        elif event_type == "response.created":
            self._wake()
            self.pill.begin_response(
                str(data.get("response_id", "")),
                str(data.get("route", "answer")),
            )
        elif event_type == "response.text.delta":
            self.pill.append_response_text(str(data.get("delta", "")))
        elif event_type == "response.text.done":
            self.pill.finish_response_text(str(data.get("text", "")))
        elif event_type == "response.audio.started":
            self._wake()
            self.pill.set_state("speaking")
        elif event_type == "response.audio.stopped":
            self._restore_state()
            self._schedule_idle()
        elif event_type == "computer.commands":
            self._wake()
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
            self._wake()
            self.pill.show_confirm(
                str(data.get("response_id", "")),
                str(data.get("prompt", "")),
                [str(option) for option in data.get("options") or []],
            )
        elif event_type == "confirm.closed":
            # Answered another way (for example by voice): drop the card so its
            # buttons are not left on screen for a settled question.
            self.pill.close_confirm(str(data.get("response_id", "")))
        elif event_type == "response.done":
            status = str(data.get("status", "completed"))
            self.pill.finish_response(status)
            if status != "failed":
                self._restore_state()
            self._schedule_idle()
        elif event_type == "error":
            self._wake()
            self.pill.set_state("error")
            if not self.pill.reply.isVisible():
                self.pill.begin_response("error", "error")
            self.pill.finish_response_text(
                str(data.get("message", strings.text(self.locale, "unknown_error")))
            )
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


def run_up(config: dict[str, Any]) -> int:
    """Build and run the resident duplex session with the floating overlay."""
    from localdive import api
    from localdive.events import bus as application_bus
    from localdive.session.autostart import AutostartManager
    from localdive.session.duplex import create_local_session

    _set_dpi_awareness()
    app = QApplication.instance() or QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("localdive")
    session = create_local_session(config)
    overlay = OverlayApp(
        session,
        autostart=AutostartManager(),
        application_bus=application_bus,
        hotkey_settings=dict(config.get("hotkeys") or {}),
        locale=str(config.get("language") or "").strip() or None,
    )
    session_overlay = SessionOverlay(overlay.pointer, parent=overlay)
    api.attach_overlay(session_overlay)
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
        close_session_overlay = getattr(session_overlay, "close", None)
        if callable(close_session_overlay):
            close_session_overlay()
        overlay.close()
