"""The overlay application: pill, pointer layers, hotkeys, voice session and the agent worker.

Qt owns the main thread. The agent, the audio stack and the hotkey listener run on worker
threads; everything they want from the GUI goes through the event bus and Qt signals.

Bus contract used here:
- in: status (text), transcript (text), point (x, y, label, or point=Point),
  confirm_request (prompt), capture (hide), done (summary), error (message), stop
- out: transcript (text, final, source), stop (source), confirm_reply (allowed)
"""

from __future__ import annotations

import logging
import signal
import sys
import threading
import time
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QThread, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from localdive import api
from localdive.events import EventBus
from localdive.events import bus as default_bus
from localdive.hotkeys import DOUBLE_TAP_SECONDS, GlobalHotkeys
from localdive.interfaces import Point
from localdive.overlay import theme
from localdive.overlay.confirm import DEFAULT_TIMEOUT, ConfirmCard, ask_confirm
from localdive.overlay.pill import Pill
from localdive.overlay.pointer import PointerOverlay
from localdive.voice.commands import STOP_WORDS, is_stop_phrase

log = logging.getLogger("localdive.overlay")

DEFAULT_CURSOR_SPEED = 1200.0  # pixels per second
DEFAULT_CONFIG: dict[str, Any] = {
    "mode": "do",
    "max_steps": 25,
    "yes": False,
    "reduced_motion": None,
    "cursor_speed": DEFAULT_CURSOR_SPEED,
    "confirm_timeout": DEFAULT_TIMEOUT,
    "hotkeys": {},
    "voice": {},
}
NESTED_KEYS = ("hotkeys", "voice")
CAPTURE_ACK_TIMEOUT = 1.0
CAPTURE_SETTLE_SECONDS = 0.03
WORKER_HANDOVER_SECONDS = 10.0

Box = tuple[int, int, int, int]


def merge_config(config: dict[str, Any] | None) -> dict[str, Any]:
    """Defaults under the given config, nested tables merged one level deep."""
    config = config or {}
    merged = {**DEFAULT_CONFIG, **config}
    for key in NESTED_KEYS:
        merged[key] = {**DEFAULT_CONFIG[key], **config.get(key, {})}
    return merged


def parse_point(data: dict[str, Any]) -> tuple[int, int, str, Box | None]:
    """Read a ``point`` event. Accepts a Point, a mapping, a pair or separate x and y keys."""
    label = str(data.get("label") or data.get("note") or "")
    box = _box(data.get("box"))
    raw = data.get("point")
    if isinstance(raw, Point):
        return raw.x, raw.y, label or raw.note, raw.box
    if isinstance(raw, dict):
        return int(raw["x"]), int(raw["y"]), label, box if box is not None else _box(raw.get("box"))
    if isinstance(raw, (tuple, list)) and len(raw) == 2:
        return int(raw[0]), int(raw[1]), label, box
    if "x" in data and "y" in data:
        return int(data["x"]), int(data["y"]), label, box
    raise ValueError(f"cannot read a point from {data!r}")


def _box(box: Any) -> Box | None:
    if box is None:
        return None
    x1, y1, x2, y2 = (int(value) for value in box)
    return x1, y1, x2, y2


class _ConfirmRequest:
    """Carries a confirmation between the agent thread and the GUI thread."""

    def __init__(self, prompt: str, extra: dict[str, Any] | None = None) -> None:
        self.prompt = prompt
        self.extra = extra or {}
        self.event = threading.Event()
        self.result: bool | None = None

    def resolve(self, result: bool) -> None:
        self.result = result
        self.event.set()

    def wait(self, timeout: float) -> bool:
        self.event.wait(timeout)
        return bool(self.result)


def _confirm_request_from_event(data: dict[str, Any]) -> _ConfirmRequest:
    prompt_keys = ("prompt", "text", "message")
    prompt = str(next((data[key] for key in prompt_keys if data.get(key)), ""))
    extra = {key: value for key, value in data.items() if key not in prompt_keys}
    return _ConfirmRequest(prompt, extra)


class _CaptureRequest:
    def __init__(self, hidden: bool) -> None:
        self.hidden = hidden
        self.event = threading.Event()


def _on_gui_thread() -> bool:
    app = QGuiApplication.instance()
    return app is not None and QThread.currentThread() is app.thread()


class OverlayController(QObject):
    """Implements the Overlay protocol from any thread and mirrors bus events onto the widgets."""

    transcript_changed = Signal(str)
    _transcript = Signal(str)
    _status = Signal(str)
    _point = Signal(int, int, str, object)
    _box = Signal(object, str)
    _glide = Signal(int, int)
    _clear = Signal()
    _confirm = Signal(object)
    _capture = Signal(object)

    def __init__(
        self,
        pill: Pill,
        pointer: PointerOverlay,
        *,
        bus: EventBus | None = None,
        confirm_timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        super().__init__()
        self._bus = bus if bus is not None else default_bus
        self.pill = pill
        self.pointer = pointer
        self.confirm_timeout = confirm_timeout
        self.card: ConfirmCard | None = None
        self._unsubscribers: list[Callable[[], None]] = []
        self._pill_was_visible = True
        self._transcript.connect(self._set_transcript)
        self._status.connect(self._set_status)
        self._point.connect(self._show_point)
        self._box.connect(self._show_box)
        self._glide.connect(self._glide_to)
        self._clear.connect(self._clear_marks)
        self._confirm.connect(self._show_confirm)
        self._capture.connect(self._apply_capture)

    @property
    def bus(self) -> EventBus:
        return self._bus

    # ---------------------------------------------------------------- bus wiring

    def attach(self) -> None:
        """Subscribe to the bus. Handlers may run on any thread; they only emit Qt signals."""
        if self._unsubscribers:
            return
        bus = self._bus
        self._unsubscribers = [
            bus.on("status", lambda text="", **_: self._status.emit(str(text))),
            bus.on("transcript", lambda text="", **_: self._transcript.emit(str(text))),
            bus.on("point", lambda **data: self._point.emit(*parse_point(data))),
            bus.on(
                "confirm_request",
                lambda **data: self._confirm.emit(_confirm_request_from_event(data)),
            ),
            bus.on(
                "capture", lambda hide=False, **_: self._capture.emit(_CaptureRequest(bool(hide)))
            ),
        ]

    def detach(self) -> None:
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        self._unsubscribers = []

    # ---------------------------------------------------------------- Overlay protocol

    def show_point(self, point: Point, label: str = "") -> None:
        self._point.emit(point.x, point.y, label or point.note, point.box)

    def show_box(self, box: Box, label: str = "") -> None:
        self._box.emit(tuple(box), label)

    def clear(self) -> None:
        self._clear.emit()

    def set_status(self, status: str) -> None:
        self._status.emit(status)

    def glide_to(self, x: int, y: int) -> None:
        """Glide the ghost cursor to a point before a click."""
        self._glide.emit(x, y)

    def ask_confirm(self, prompt: str) -> bool:
        """Block the calling thread until the user allows or denies. Denies on timeout."""
        if _on_gui_thread():
            return ask_confirm(prompt, timeout=self.confirm_timeout)
        request = _ConfirmRequest(prompt)
        self._confirm.emit(request)
        request.wait(self.confirm_timeout + 2.0 if self.confirm_timeout > 0 else 3600.0)
        return bool(request.result)

    def hide_for_capture(self, hidden: bool) -> None:
        """Hide the overlay for a screenshot (the Linux fallback) and wait until it is applied."""
        request = _CaptureRequest(hidden)
        self._capture.emit(request)
        request.event.wait(CAPTURE_ACK_TIMEOUT)
        if hidden:
            # The window server needs a moment to drop the window from the composited frame.
            time.sleep(CAPTURE_SETTLE_SECONDS)

    def answer_confirm(self, text: str) -> bool:
        """Pass a spoken or typed answer to an open confirm card."""
        return self.card is not None and not self.card.resolved and self.card.answer(text)

    # ---------------------------------------------------------------- GUI slots

    @Slot(str)
    def _set_transcript(self, text: str) -> None:
        self.pill.set_transcript(text)
        self.transcript_changed.emit(text)

    @Slot(str)
    def _set_status(self, text: str) -> None:
        self.pill.set_status(text)

    @Slot(int, int, str, object)
    def _show_point(self, x: int, y: int, label: str, box: Box | None) -> None:
        self.pointer.show_point(x, y, label)
        if box is not None:
            self.pointer.show_box(box, label)
        self.pointer.glide_to(x, y)

    @Slot(object, str)
    def _show_box(self, box: Box, label: str) -> None:
        self.pointer.show_box(box, label)

    @Slot(int, int)
    def _glide_to(self, x: int, y: int) -> None:
        self.pointer.glide_to(x, y)

    @Slot()
    def _clear_marks(self) -> None:
        self.pointer.clear()

    @Slot(object)
    def _show_confirm(self, request: _ConfirmRequest) -> None:
        if self.card is not None and not self.card.resolved:
            self.card.deny()
        self.card = ConfirmCard(request.prompt, timeout=self.confirm_timeout)
        self.card.finished.connect(request.resolve)
        self.card.finished.connect(lambda allowed: self._confirm_closed(request, allowed))
        self.card.show_card()

    def _confirm_closed(self, request: _ConfirmRequest, allowed: bool) -> None:
        card, self.card = self.card, None
        if card is not None:
            card.deleteLater()
        self._bus.emit("confirm_reply", allowed=allowed, **request.extra)

    @Slot(object)
    def _apply_capture(self, request: _CaptureRequest) -> None:
        was_hidden = self.pointer.hidden_for_capture
        if request.hidden and not was_hidden:
            self._pill_was_visible = self.pill.isVisible()
        self.pointer.hide_for_capture(request.hidden)
        if request.hidden:
            self.pill.setVisible(False)
        elif was_hidden:
            self.pill.setVisible(self._pill_was_visible)
        request.event.set()


class OverlayApp(QObject):
    """Wires the widgets, the bus, the hotkeys, the voice session and the agent worker together."""

    text_focus_requested = Signal()
    session_ready = Signal(object)
    _goal = Signal(str)
    _done = Signal(str)
    _error = Signal(str)
    _stopped = Signal()

    def __init__(
        self,
        config: dict[str, Any] | None = None,
        *,
        bus: EventBus | None = None,
        run_task: Callable[..., Any] | None = None,
        voice_factory: Callable[[dict[str, Any], OverlayController], Any] | None = None,
        hotkeys_factory: Callable[[dict[str, Any], QObject], Any] | None = None,
    ) -> None:
        super().__init__()
        self.config = merge_config(config)
        self._bus = bus if bus is not None else default_bus
        self._run_task = run_task if run_task is not None else api.run_task
        self._voice_factory = voice_factory if voice_factory is not None else build_voice_session
        self._hotkeys_factory = hotkeys_factory if hotkeys_factory is not None else build_hotkeys
        theme.set_reduced_motion(self.config["reduced_motion"])
        self._pill = Pill(mode=self.config["mode"])
        self._pointer = PointerOverlay(cursor_speed=self.config["cursor_speed"])
        self.controller = OverlayController(
            self._pill,
            self._pointer,
            bus=self._bus,
            confirm_timeout=self.config["confirm_timeout"],
        )
        self.session: Any | None = None
        self.hotkeys: Any | None = None
        self.task_running = False
        self._closing = False
        self._started = False
        self._worker: threading.Thread | None = None
        self._unsubscribers: list[Callable[[], None]] = []
        self._connect()

    # ---------------------------------------------------------------- lifecycle

    def start(self) -> None:
        """Show the overlay and start the worker threads. Call on the GUI thread."""
        if self._started:
            return
        self._started = True
        self._pointer.sync_screens()
        self.controller.attach()
        # Bus handlers run on the emitting thread, so they only forward to Qt signals.
        self._unsubscribers = [
            self._bus.on("done", lambda **data: self._done.emit(str(data.get("summary") or ""))),
            self._bus.on("error", self._on_bus_error),
            self._bus.on("stop", lambda **data: self._stopped.emit()),
        ]
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            self._pill.place(screen)
        self._pill.show_pill()
        self._pill.set_status("Ready")
        gui = QGuiApplication.instance()
        if gui is not None:
            gui.screenAdded.connect(self._screens_changed)
            gui.screenRemoved.connect(self._screens_changed)
        threading.Thread(target=self._start_hotkeys, name="localdive-hotkeys", daemon=True).start()
        if self.config["voice"].get("enabled", True):
            threading.Thread(target=self._start_voice, name="localdive-voice", daemon=True).start()

    def close(self) -> None:
        """Stop the listener, the session and the worker threads, then hide everything."""
        self._closing = True
        if not self._started:
            return
        self._started = False
        self.controller.detach()
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        self._unsubscribers = []
        if self.hotkeys is not None:
            self.hotkeys.stop()
            self.hotkeys = None
        if self.session is not None:
            self.session.close()
            self.session = None
        self._pointer.clear()
        self._pill.hide()

    # ---------------------------------------------------------------- wiring

    def _connect(self) -> None:
        self._pill.text_submitted.connect(self._on_text_submitted)
        self._pill.stop_clicked.connect(self._on_stop_clicked)
        self._pill.mode_changed.connect(self._on_mode_changed)
        self.controller.transcript_changed.connect(self._on_transcript)
        self.text_focus_requested.connect(self._pill.focus_text)
        self.session_ready.connect(self._on_session_ready)
        self._goal.connect(self._start_task)
        self._done.connect(self._on_done)
        self._error.connect(self._on_error)
        self._stopped.connect(self._on_stop_event)

    @Slot()
    def _screens_changed(self, *args: Any) -> None:
        self._pointer.sync_screens()

    # ---------------------------------------------------------------- slots

    def _on_transcript(self, text: str) -> None:
        self._pill.set_transcript(text)
        if self.controller.answer_confirm(text):
            return
        stop = (
            self.session.is_stop_phrase(text) if self.session is not None else is_stop_phrase(text)
        )
        if stop:
            if self.session is None:
                self._bus.emit("stop", source="text")
            return
        self.submit_goal(text)

    def _on_bus_error(self, message: str = "", **data: Any) -> None:
        self._error.emit(str(message or data))

    @Slot(str)
    def _on_done(self, summary: str) -> None:
        self._set_task_running(False)
        self._pill.set_status("Done")
        if summary:
            self._pill.set_transcript(summary)

    @Slot(str)
    def _on_error(self, message: str) -> None:
        self._set_task_running(False)
        self._pill.set_status(f"Error: {message}")

    @Slot()
    def _on_stop_event(self) -> None:
        self._pill.set_status("Stopping")

    def _on_text_submitted(self, text: str) -> None:
        self._bus.emit("transcript", text=text, final=True, source="text")

    def _on_stop_clicked(self) -> None:
        self._bus.emit("stop", source="button")

    def _on_mode_changed(self, mode: str) -> None:
        self.config["mode"] = mode

    @Slot(object)
    def _on_session_ready(self, session: Any) -> None:
        if self._closing:
            session.close()
            return
        self.session = session
        self._pill.set_status("Ready")

    # ---------------------------------------------------------------- agent worker

    def submit_goal(self, text: str) -> None:
        """Start a task for an utterance. Queued to the GUI thread when called elsewhere."""
        self._goal.emit(text)

    @Slot(str)
    def _start_task(self, goal: str) -> None:
        goal = goal.strip()
        if not goal or self._closing:
            return
        self._pill.set_transcript(goal)
        if self.task_running:
            self._bus.emit("stop", source="text")
        self._pill.set_status("Thinking")
        previous = self._worker
        self._worker = threading.Thread(
            target=self._run_goal,
            args=(goal, self._pill.mode, previous),
            name="localdive-agent",
            daemon=True,
        )
        self._worker.start()

    def _run_goal(self, goal: str, mode: str, previous: threading.Thread | None) -> None:
        # A replaced task waits here so two agents never act at once.
        if previous is not None and previous.is_alive():
            previous.join(WORKER_HANDOVER_SECONDS)
        if self._closing:
            return
        self._set_task_running(True)
        try:
            self._run_task(goal=goal, mode=mode, max_steps=self.config["max_steps"])
        except Exception:
            log.exception("task failed")
            self._bus.emit("error", message=f"the task {goal!r} failed")
        finally:
            self._set_task_running(False)

    def _set_task_running(self, running: bool) -> None:
        self.task_running = running
        if self.session is not None:
            self.session.task_running = running

    # ---------------------------------------------------------------- hotkeys and voice

    def _start_hotkeys(self) -> None:
        try:
            hotkeys = self._hotkeys_factory(self.config, self)
            if self._closing:
                hotkeys.stop()
                return
            self.hotkeys = hotkeys
            hotkeys.start()
            if self._closing:
                hotkeys.stop()
                self.hotkeys = None
        except Exception as exc:
            self.hotkeys = None
            log.error("hotkeys are unavailable: %s", exc)
            self._bus.emit("error", message=f"hotkeys unavailable: {exc}")

    def _start_voice(self) -> None:
        try:
            session = self._voice_factory(self.config, self.controller)
            if session is None:
                return
            # Opening the microphone belongs on this worker thread, never on the GUI thread.
            try:
                session.start()
            except Exception:
                session.close()
                raise
        except Exception as exc:
            log.error("voice is unavailable: %s", exc)
            self._bus.emit("error", message=f"voice unavailable: {exc}")
            return
        if self._closing:
            session.close()
            return
        self.session_ready.emit(session)

    def request_ptt(self, pressed: bool) -> None:
        """Hotkey callback for push-to-talk. Runs on the listener thread."""
        session = self.session
        if session is None:
            return
        if pressed:
            session.press()
        else:
            session.release()

    def request_stop(self) -> None:
        """Hotkey callback for the stop chord. Runs on the listener thread."""
        self._bus.emit("stop", source="hotkey")


def build_hotkeys(config: dict[str, Any], app: OverlayApp) -> GlobalHotkeys:
    """The global listener for the configured hotkeys."""
    settings = {**GlobalHotkeys.defaults(), **config["hotkeys"]}
    return GlobalHotkeys(
        ptt=settings["ptt"],
        textbox=settings["textbox"],
        stop=settings["stop"],
        double_tap=float(settings.get("double_tap_ms", DOUBLE_TAP_SECONDS * 1000)) / 1000.0,
        on_ptt_press=lambda: app.request_ptt(True),
        on_ptt_release=lambda: app.request_ptt(False),
        on_textbox=app.text_focus_requested.emit,
        on_stop=app.request_stop,
    )


def build_voice_session(config: dict[str, Any], controller: OverlayController) -> Any | None:
    """Load the voice stack. Returns None when the user declines a model download."""
    try:
        from localdive.voice import audio, models, stt, tts, vad
        from localdive.voice.session import VoiceSession
    except (ImportError, OSError) as exc:
        raise RuntimeError('voice needs the extra: pip install "localdive[voice]"') from exc

    voice = config["voice"]
    stt_key = _model_key(
        voice.get("stt", "default"),
        {"default": models.DEFAULT_STT, "multilingual": models.DEFAULT_STT_MULTILINGUAL},
    )
    if stt_key is None:
        return None
    tts_key = _model_key(
        voice.get("tts", "default"),
        {"default": models.DEFAULT_TTS, "light": models.DEFAULT_TTS_LIGHT},
    )
    tts_settings = config.get("tts", {})
    use_voxcpm = tts_settings.get("engine") == "voxcpm"
    hands_free = bool(voice.get("hands_free"))
    threads = int(voice.get("num_threads", 1))
    keys = (
        [stt_key]
        + ([tts_key] if tts_key and not use_voxcpm else [])
        + ([models.DEFAULT_VAD] if hands_free else [])
    )

    pending = models.missing(keys)
    if pending and not config["yes"]:
        total = sum(info.size for info in pending)
        if not controller.ask_confirm(
            f"Download {len(pending)} voice models ({models.format_size(total)})?"
        ):
            return None
    models.ensure_models(keys, progress=_progress_reporter(controller.bus))

    speaker = None
    if tts_key:
        speaker = tts.make_tts(
            tts_settings,
            key=tts_key,
            voice=voice.get("voice") or None,
            player=audio.AudioPlayer(device=voice.get("output_device")),
            num_threads=threads,
        )
    detector = vad.SileroVad(models.ensure_model(models.DEFAULT_VAD)) if hands_free else None
    return VoiceSession(
        stt.load_stt(stt_key, num_threads=threads),
        audio.Recorder(device=voice.get("input_device")),
        tts=speaker,
        vad=detector,
        bus=controller.bus,
        stop_words=tuple(voice.get("stop_words") or STOP_WORDS),
    )


def _model_key(value: Any, aliases: dict[str, str]) -> str | None:
    if value in (None, "", "none", "off"):
        return None
    text = str(value)
    return aliases.get(text, text)


def _progress_reporter(bus: EventBus) -> Callable[[str, int, int | None], None]:
    def report(key: str, received: int, total: int | None) -> None:
        if total:
            bus.emit("status", text=f"Downloading voice models {received * 100 // total}%")
        else:
            bus.emit("status", text="Downloading voice models")

    return report


def _set_dpi_awareness() -> None:
    """Windows: physical pixels from the start, so the overlay lines up with the desktop."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass


def run_up(config: dict[str, Any] | None = None) -> int:
    """Bring up the overlay and run until the user quits. Call on the main thread."""
    _set_dpi_awareness()
    app = QApplication.instance() or QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("localdive")
    overlay = OverlayApp(config)
    overlay.start()
    quit_requested = threading.Event()

    def on_sigint(signum: int, frame: Any) -> None:
        quit_requested.set()

    signal.signal(signal.SIGINT, on_sigint)

    def check_quit() -> None:
        if quit_requested.is_set():
            app.quit()

    # Qt's event loop does not return to Python by itself, so a timer lets the SIGINT handler run.
    keepalive = QTimer()
    keepalive.setInterval(250)
    keepalive.timeout.connect(check_quit)
    keepalive.start()
    try:
        return int(app.exec())
    finally:
        keepalive.stop()
        overlay.close()
