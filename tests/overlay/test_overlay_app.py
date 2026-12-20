import gc
import threading
import time

from PySide6.QtCore import QCoreApplication, QEvent, QPointF, QRect, Qt
from PySide6.QtGui import QCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget

from localdive.events import EventBus as ApplicationEventBus
from localdive.interfaces import Point
from localdive.overlay import model_settings, strings, theme
from localdive.overlay.app import FakeSession, OverlayApp, SessionOverlay
from localdive.overlay.pill import ActionState, Pill
from localdive.overlay.pointer import PointerOverlay


class FakeScreen:
    def __init__(self, name: str = "screen", rect: QRect | None = None) -> None:
        self._name = name
        self._rect = rect if rect is not None else QRect(0, 0, 800, 500)

    def name(self) -> str:
        return self._name

    def geometry(self) -> QRect:
        return QRect(self._rect)

    def devicePixelRatio(self) -> float:
        return 1.0


class FakeAutostart:
    def __init__(self) -> None:
        self.enabled = False
        self.calls: list[str] = []

    def status(self) -> bool:
        return self.enabled

    def enable(self) -> None:
        self.enabled = True
        self.calls.append("enable")

    def disable(self) -> None:
        self.enabled = False
        self.calls.append("disable")


REPLACED = "ctrl+alt+l is not free on this computer, so localdive uses ctrl+shift+space"


def wait_for(condition, pump, message: str) -> None:
    deadline = time.monotonic() + 1
    while not condition():
        if time.monotonic() >= deadline:
            raise AssertionError(message)
        pump(0.01)


class FakeHotkeys:
    def __init__(self, toggle, cancel) -> None:
        self.toggle = toggle
        self.cancel = cancel
        self.started = False
        self.stopped = False
        self.active = {
            "push_to_talk": "ctrl+alt+shift+space",
            "text_box": "ctrl+shift+space",
            "stop": "escape",
        }

    def start(self) -> list[str]:
        self.started = True
        return [REPLACED]

    def stop(self) -> None:
        self.stopped = True


def make_app(backdrop) -> tuple[OverlayApp, FakeSession]:
    session = FakeSession()
    pill = Pill(palette=theme.Palette.for_mode("dark"))
    pointer = PointerOverlay(screens=[FakeScreen()], parent=backdrop)
    app = OverlayApp(session, pill=pill, pointer=pointer, hotkeys_factory=FakeHotkeys)
    app.start()
    return app, session


def test_notices_replace_the_bar_message_and_leave_text_input_usable(qapp, backdrop, pump) -> None:
    app, session = make_app(backdrop)
    try:
        session.emit("notice", message="Microphone lost. Reconnect it.")
        wait_for(
            lambda: app.pill._transcript.text() == "Microphone lost. Reconnect it.",
            pump,
            "microphone notice did not reach the bar",
        )
        session.emit("notice", message="The speaker is unavailable.")
        wait_for(
            lambda: app.pill._transcript.text() == "The speaker is unavailable.",
            pump,
            "the second notice did not replace the first",
        )
        assert app.pill._last_request == ""
        session.emit("input_text", text="Open the editor")
        wait_for(
            lambda: app.pill._transcript.text() == "Open the editor",
            pump,
            "text input did not replace the notice",
        )
        assert app.pill._last_request == "Open the editor"
    finally:
        app.close()


def test_a_notice_preserves_the_running_reply_and_action_chips(qapp, backdrop, pump) -> None:
    app, session = make_app(backdrop)
    try:
        session.emit("input_text", text="Click Send")
        session.emit("response.created", response_id="notice-r1", route="act")
        session.emit("response.text.delta", response_id="notice-r1", delta="Finding Send.")
        session.emit(
            "computer.commands",
            response_id="notice-r1",
            commands=[{"id": "notice-c1", "kind": "click", "label": "Click Send"}],
        )
        wait_for(
            lambda: "notice-c1" in app.pill.reply.action_chips,
            pump,
            "the running action was not displayed",
        )
        chip = app.pill.reply.action_chips["notice-c1"]
        session.emit("notice", message="Microphone lost. You can still type.")
        wait_for(
            lambda: app.pill._transcript.text() == "Microphone lost. You can still type.",
            pump,
            "the notice was not displayed during the task",
        )
        assert app.pill.reply.current_text == "Finding Send."
        assert app.pill.reply.action_chips["notice-c1"] is chip
        assert app.pill._last_request == "Click Send"
        assert app.pill.state == "acting"
    finally:
        app.close()


def test_scripted_events_drive_every_overlay_surface(qapp, backdrop, pump) -> None:
    theme.set_reduced_motion(True)
    app, session = make_app(backdrop)

    session.emit(
        "session.state",
        listening=True,
        speaking=False,
        acting=False,
        mic_muted=False,
        reply_voice=True,
    )
    session.emit("input_audio.level", rms=0.42)
    session.emit("transcript.partial", item_id="i1", text="click the")
    session.emit("transcript.final", item_id="i1", text="click the Send button")
    session.emit("response.created", response_id="r1", item_id="i1", route="act")
    session.emit("response.text.delta", response_id="r1", delta="Finding Send. ")
    session.emit(
        "computer.commands",
        response_id="r1",
        commands=[{"id": "c1", "kind": "click", "label": "Click Send"}],
    )
    session.emit("pointer.show", x=690, y=80, label="Send")
    session.emit(
        "computer.command.results", response_id="r1", results=[{"id": "c1", "ok": True}]
    )
    session.emit("response.text.done", response_id="r1", text="Clicked Send.")
    session.emit("response.done", response_id="r1", status="completed")
    wait_for(
        lambda: app.pill.state == "listening"
        and app.pill._mic.level == 0.42
        and app.pill._transcript.text() == "click the Send button"
        and app.pill.reply.current_text == "Clicked Send."
        and app.pill.reply.action_chips.get("c1") is not None
        and app.pill.reply.action_chips["c1"].state is ActionState.DONE
        and app.pointer.layers[0]._ring is not None,
        pump,
        "scripted events were not handled",
    )

    assert app.pill.state == "listening"
    assert app.pill._mic.level == 0.42
    assert app.pill._transcript.text() == "click the Send button"
    assert app.pill.reply.current_text == "Clicked Send."
    assert app.pill.reply.action_chips["c1"].state is ActionState.DONE
    assert app.pointer.layers[0]._ring is not None

    session.emit("pointer.hide")
    deadline = time.monotonic() + 1
    while app.pointer.layers[0]._ring is not None and time.monotonic() < deadline:
        pump(0.01)
    assert app.pointer.layers[0]._ring is None, "pointer hide event was not handled"
    app.close()
    theme.set_reduced_motion(None)


def _glide_on_a_worker(overlay: SessionOverlay, point: Point, returned: list[bool]) -> None:
    worker = threading.Thread(
        target=lambda: (overlay.glide_to(point), returned.append(True)), daemon=True
    )
    worker.start()
    return worker


def test_session_overlay_reports_the_arrival_of_the_ghost(qapp, backdrop, pump) -> None:
    theme.set_reduced_motion(False)
    pointer = PointerOverlay(screens=[FakeScreen()], parent=backdrop)
    overlay = SessionOverlay(pointer, parent=backdrop)
    returned: list[bool] = []

    worker = _glide_on_a_worker(overlay, Point(690, 80), returned)
    layer = pointer.layers[0]
    wait_for(lambda: layer._glide is not None, pump, "the glide did not start")
    assert not returned

    layer._glide.setCurrentTime(theme.GHOST_GLIDE_MS)
    worker.join(1)

    assert returned == [True]
    assert layer._ghost == QPointF(690, 80)
    theme.set_reduced_motion(None)


def test_session_overlay_glide_jumps_at_once_under_reduced_motion(qapp, backdrop, pump) -> None:
    theme.set_reduced_motion(True)
    pointer = PointerOverlay(screens=[FakeScreen()], parent=backdrop)
    overlay = SessionOverlay(pointer, parent=backdrop)
    returned: list[bool] = []

    worker = _glide_on_a_worker(overlay, Point(690, 80), returned)
    wait_for(lambda: returned == [True], pump, "the jump was not reported")
    worker.join(1)

    layer = pointer.layers[0]
    assert layer._glide is None
    assert layer._ghost == QPointF(690, 80)
    theme.set_reduced_motion(None)


def test_session_overlay_glide_off_every_screen_returns_at_once(qapp, backdrop, pump) -> None:
    theme.set_reduced_motion(False)
    pointer = PointerOverlay(screens=[FakeScreen()], parent=backdrop)
    overlay = SessionOverlay(pointer, parent=backdrop)
    returned: list[bool] = []

    worker = _glide_on_a_worker(overlay, Point(9000, 80), returned)
    wait_for(lambda: returned == [True], pump, "the miss was not reported")
    worker.join(1)

    assert pointer.layers[0]._ghost is None
    theme.set_reduced_motion(None)


def test_session_overlay_drops_every_arrival_after_it_fires(
    qapp, backdrop, pump, monkeypatch
) -> None:
    """The layers live for the whole session: a later glide must not fire an earlier arrival."""
    theme.set_reduced_motion(False)

    class CountedEvent(threading.Event):
        def __init__(self) -> None:
            super().__init__()
            self.sets = 0

        def set(self) -> None:
            self.sets += 1
            super().set()

    monkeypatch.setattr(threading, "Event", CountedEvent)
    try:
        pointer = PointerOverlay(screens=[FakeScreen()], parent=backdrop)
        overlay = SessionOverlay(pointer, parent=backdrop)
        layer = pointer.layers[0]
        arrivals: list[CountedEvent] = []

        for _ in range(3):
            returned: list[bool] = []
            before = layer._glide
            worker = _glide_on_a_worker(overlay, Point(690, 80), returned)
            wait_for(
                lambda before=before: layer._glide is not None and layer._glide is not before,
                pump,
                "the glide did not start",
            )
            assert isinstance(overlay._state.active_arrival, CountedEvent)
            arrivals.append(overlay._state.active_arrival)
            layer._glide.setCurrentTime(theme.GHOST_GLIDE_MS)
            worker.join(1)
            assert returned == [True]

        assert [event.sets for event in arrivals] == [1, 1, 1]
    finally:
        theme.set_reduced_motion(None)


def test_session_overlay_superseded_glide_wakes_prior_worker(
    qapp, backdrop, pump, monkeypatch
) -> None:
    """Starting a second glide while one is in flight wakes the earlier worker at once."""
    theme.set_reduced_motion(False)

    class CountedEvent(threading.Event):
        def __init__(self) -> None:
            super().__init__()
            self.sets = 0

        def set(self) -> None:
            self.sets += 1
            super().set()

    monkeypatch.setattr(threading, "Event", CountedEvent)
    try:
        pointer = PointerOverlay(screens=[FakeScreen()], parent=backdrop)
        overlay = SessionOverlay(pointer, parent=backdrop)
        layer = pointer.layers[0]

        first_returned: list[bool] = []
        first_worker = _glide_on_a_worker(overlay, Point(200, 80), first_returned)
        wait_for(lambda: layer._glide is not None, pump, "first glide did not start")
        first_glide = layer._glide
        first_arrival = overlay._state.active_arrival
        assert isinstance(first_arrival, CountedEvent)

        second_returned: list[bool] = []
        second_worker = _glide_on_a_worker(overlay, Point(690, 80), second_returned)
        wait_for(
            lambda: layer._glide is not None and layer._glide is not first_glide,
            pump,
            "second glide did not supersede first",
        )
        second_arrival = overlay._state.active_arrival
        assert isinstance(second_arrival, CountedEvent)

        first_worker.join(0.2)
        assert first_returned == [True]
        assert not second_returned

        layer._glide.setCurrentTime(theme.GHOST_GLIDE_MS)
        second_worker.join(1)
        assert second_returned == [True]
        assert [first_arrival.sets, second_arrival.sets] == [1, 1]
    finally:
        theme.set_reduced_motion(None)


def test_session_overlay_ignores_stale_layer_finish_after_switching_screens(
    qapp, backdrop, pump
) -> None:
    """A lingering glide on another screen must not wake the active screen's worker."""
    theme.set_reduced_motion(False)
    try:
        screens = [
            FakeScreen("left", QRect(0, 0, 800, 500)),
            FakeScreen("right", QRect(800, 0, 800, 500)),
        ]
        pointer = PointerOverlay(screens=screens, parent=backdrop)
        overlay = SessionOverlay(pointer, parent=backdrop)
        left, right = pointer.layers

        left_returned: list[bool] = []
        left_worker = _glide_on_a_worker(overlay, Point(200, 80), left_returned)
        wait_for(lambda: left._glide is not None, pump, "left glide did not start")

        right_returned: list[bool] = []
        right_worker = _glide_on_a_worker(overlay, Point(1000, 80), right_returned)
        wait_for(lambda: right._glide is not None, pump, "right glide did not start")
        left_worker.join(0.2)
        assert left_returned == [True]
        assert not right_returned

        # Finishing the old left-screen glide must not wake the right-screen worker.
        left._glide.setCurrentTime(theme.GHOST_GLIDE_MS)
        pump(0.02)
        assert not right_returned

        right._glide.setCurrentTime(theme.GHOST_GLIDE_MS)
        right_worker.join(1)
        assert right_returned == [True]
    finally:
        theme.set_reduced_motion(None)


def test_session_overlay_close_wakes_worker_and_ignores_future_glides(
    qapp, backdrop, pump
) -> None:
    """Closing the overlay unblocks any waiting worker immediately without waiting for timeout."""
    theme.set_reduced_motion(False)
    try:
        pointer = PointerOverlay(screens=[FakeScreen()], parent=backdrop)
        overlay = SessionOverlay(pointer, parent=backdrop)
        layer = pointer.layers[0]

        returned: list[bool] = []
        worker = _glide_on_a_worker(overlay, Point(690, 80), returned)
        wait_for(lambda: layer._glide is not None, pump, "the glide did not start")
        assert not returned

        overlay.close()
        worker.join(0.2)
        assert returned == [True]

        after_close: list[bool] = []
        later_worker = _glide_on_a_worker(overlay, Point(120, 80), after_close)
        later_worker.join(0.2)
        assert after_close == [True]
    finally:
        theme.set_reduced_motion(None)


def test_session_overlay_concurrent_teardown_raises_no_runtime_error(qapp, pump) -> None:
    """Destroying the overlay parent while workers call glide_to must not raise RuntimeError."""
    theme.set_reduced_motion(True)
    errors: list[BaseException] = []
    try:
        for _ in range(30):
            parent = QWidget()
            pointer = PointerOverlay(screens=[FakeScreen()], parent=parent)
            overlay = SessionOverlay(pointer, parent=parent)
            barrier = threading.Barrier(4)

            def run(ov: SessionOverlay = overlay, gate: threading.Barrier = barrier) -> None:
                try:
                    gate.wait(timeout=2)
                    ov.glide_to(Point(690, 80))
                except BaseException as exc:  # noqa: BLE001
                    errors.append(exc)

            workers = [threading.Thread(target=run, daemon=True) for _ in range(3)]
            for worker in workers:
                worker.start()
            barrier.wait(timeout=2)
            parent.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            qapp.processEvents()
            for worker in workers:
                worker.join(1)
                assert not worker.is_alive()

        assert errors == []
    finally:
        theme.set_reduced_motion(None)


def test_controls_call_the_duplex_session(qapp, backdrop, pump) -> None:
    app, session = make_app(backdrop)

    app.pill._field.setText("open settings")
    app.pill._field.returnPressed.emit()
    app.pill._mic.click()
    app.pill._voice.click()
    app.pill.cancel_requested.emit()
    session.emit(
        "confirm.request",
        response_id="r2",
        prompt="Send this message?",
        options=["Allow", "Deny"],
    )
    for _ in range(100):
        if app.pill.reply.confirm is not None:
            break
        pump(0.01)
    assert app.pill.reply.confirm is not None
    app.pill.reply.confirm.buttons[0].click()

    assert session.submitted_text == ["open settings"]
    assert session.mic_muted == [True]
    assert session.reply_voice == [False]
    assert session.cancel_count == 1
    assert session.confirm_answers == [("r2", "Allow")]

    app.close()
    assert session.stop_count == 1


def test_fake_session_replays_a_script_in_order(qapp, backdrop, pump) -> None:
    session = FakeSession(
        [
            (0, "transcript.partial", {"item_id": "i1", "text": "hello"}),
            (10, "transcript.final", {"item_id": "i1", "text": "hello world"}),
        ]
    )
    pill = Pill()
    app = OverlayApp(
        session,
        pill=pill,
        pointer=PointerOverlay(screens=[FakeScreen()], parent=backdrop),
        hotkeys_factory=FakeHotkeys,
    )
    app.start()
    wait_for(
        lambda: pill._transcript.text() == "hello world"
        and pill._transcript.property("partial") is False,
        pump,
        "scripted transcript was not replayed",
    )

    assert pill._transcript.text() == "hello world"
    assert pill._transcript.property("partial") is False
    app.close()


def test_tray_controls_resident_session_lifecycle(qapp, backdrop, pump, monkeypatch) -> None:
    session = FakeSession()
    autostart = FakeAutostart()
    hotkeys: list[FakeHotkeys] = []
    settings_opened: list[bool] = []
    monkeypatch.setattr(
        OverlayApp,
        "_open_model_settings",
        lambda _self: settings_opened.append(True),
    )

    def make_hotkeys(toggle, cancel):
        instance = FakeHotkeys(toggle, cancel)
        hotkeys.append(instance)
        return instance

    pill = Pill()
    app = OverlayApp(
        session,
        pill=pill,
        pointer=PointerOverlay(screens=[FakeScreen()], parent=backdrop),
        autostart=autostart,
        hotkeys_factory=make_hotkeys,
    )
    app.start()
    pump(0.05)

    assert hotkeys[0].started is True
    assert app.tray.show_action.text() == strings.text(app.locale, "show_bar")
    assert app.tray.settings_action.text() == strings.text(app.locale, "settings_models")
    assert app.tray.mute_action.isCheckable()
    assert app.tray.voice_action.isChecked()
    for _ in range(100):
        if session.shortcuts:
            break
        pump(0.01)
    assert session.shortcuts == [(hotkeys[0].active, [REPLACED])]
    session.emit("shortcuts", text_box="ctrl+shift+space")
    pump(0.01)
    shortcut_tip = f'{strings.text(app.locale, "show_localdive")} (Ctrl+Shift+Space)'
    assert pill._orb.toolTip() == shortcut_tip
    assert app.tray.show_action.toolTip() == shortcut_tip
    if app.tray.icon is not None:
        assert app.tray.icon.toolTip() == shortcut_tip

    app.tray.mute_action.trigger()
    pill._settings.click()
    app.tray.settings_action.trigger()
    app.tray.voice_action.trigger()
    app.tray.autostart_action.trigger()
    assert session.mic_muted == [True]
    assert session.reply_voice == [False]
    assert autostart.calls == ["enable"]
    assert settings_opened == [True, True]

    pill._close.click()
    assert not pill.isVisible()
    assert session.stop_count == 0

    app.tray.show_action.trigger()
    assert pill.isVisible()

    hotkeys[0].toggle()
    pump(0.05)
    assert not pill.isVisible()
    hotkeys[0].toggle()
    pump(0.05)
    assert pill.isVisible()

    app.tray.quit_action.trigger()
    assert session.stop_count == 1
    assert hotkeys[0].stopped is True


def test_model_settings_dialog_is_parented_to_the_pill(qapp, backdrop, monkeypatch) -> None:
    session = FakeSession()
    pill = Pill()
    app = OverlayApp(
        session,
        pill=pill,
        pointer=PointerOverlay(screens=[FakeScreen()], parent=backdrop),
        hotkeys_factory=FakeHotkeys,
    )
    parents: list[QWidget | None] = []

    class SettingsDialog:
        quick_check_requested = False

        def __init__(self, _locale: str, parent: QWidget) -> None:
            parents.append(parent)

        def exec(self) -> int:
            return 0

    monkeypatch.setattr(model_settings, "ModelSettingsDialog", SettingsDialog)

    app._open_model_settings()

    assert parents == [pill]
    app.deleteLater()
    pill.deleteLater()


def test_late_hotkey_start_does_not_touch_a_closed_overlay(
    qapp, backdrop, monkeypatch
) -> None:
    start_entered = threading.Event()
    release_start = threading.Event()
    delivery_entered = threading.Event()
    release_delivery = threading.Event()
    threads: list[threading.Thread] = []

    class BlockingHotkeys(FakeHotkeys):
        @property
        def active(self):
            delivery_entered.set()
            assert release_delivery.wait(5), "hotkey result was never released"
            return self._active

        @active.setter
        def active(self, value) -> None:
            self._active = value

        def start(self) -> list[str]:
            start_entered.set()
            assert release_start.wait(5), "hotkey start was never released"
            return [REPLACED]

    real_thread = threading.Thread

    def capture_thread(*args, **kwargs):
        thread = real_thread(*args, **kwargs)
        threads.append(thread)
        return thread

    monkeypatch.setattr("localdive.overlay.app.threading.Thread", capture_thread)
    session = FakeSession()
    app = OverlayApp(
        session,
        pill=Pill(),
        pointer=PointerOverlay(screens=[FakeScreen()], parent=backdrop),
        hotkeys_factory=BlockingHotkeys,
    )
    app.start()
    assert start_entered.wait(5), "hotkey start never began"
    release_start.set()
    assert delivery_entered.wait(5), "hotkey result delivery never began"

    app.close()
    del app
    gc.collect()
    release_delivery.set()
    threads[0].join(5)

    assert not threads[0].is_alive(), "hotkey worker did not stop"
    assert session.shortcuts == []


def test_the_key_of_the_bar_opens_a_folded_bar_at_once(qapp, backdrop, pump) -> None:
    """A folded bar is shown, so the key used to hide it first (#84)."""
    app, _session = idle_app(backdrop)
    pump(0.1)
    assert app.pill.isVisible() and app.pill.is_collapsed

    app._toggle_requested.emit()
    pump(0.05)
    assert app.pill.isVisible() and not app.pill.is_collapsed

    app._toggle_requested.emit()
    pump(0.05)
    assert not app.pill.isVisible()
    app.close()


def test_arabic_startup_applies_rtl_to_every_overlay_surface(
    qapp, backdrop, monkeypatch
) -> None:
    monkeypatch.setattr(strings, "system_locale", lambda: "ar")
    app, _session = make_app(backdrop)

    assert app.pill.layoutDirection() is Qt.LayoutDirection.RightToLeft
    assert app.tray.menu.layoutDirection() is Qt.LayoutDirection.RightToLeft
    assert all(
        layer.layoutDirection() is Qt.LayoutDirection.RightToLeft
        for layer in app.pointer.layers
    )

    app.close()


def test_idle_session_collapses_then_speech_expands(qapp, backdrop, pump) -> None:
    app, session = make_app(backdrop)
    app._idle_timer.setInterval(10)

    session.emit(
        "session.state",
        listening=True,
        speaking=False,
        acting=False,
        mic_muted=False,
        reply_voice=True,
    )
    for _ in range(100):
        if app.pill.is_collapsed:
            break
        pump(0.01)
    assert app.pill.is_collapsed is True

    session.emit("input_audio.speech_started", item_id="i1")
    for _ in range(100):
        if not app.pill.is_collapsed:
            break
        pump(0.01)
    assert app.pill.is_collapsed is False
    app.close()


def idle_app(backdrop) -> tuple[OverlayApp, FakeSession]:
    """An app whose bar folds 10 ms after the session goes idle."""
    app, session = make_app(backdrop)
    app._idle_timer.setInterval(10)
    session.emit(
        "session.state",
        listening=False,
        speaking=False,
        acting=False,
        mic_muted=False,
        reply_voice=False,
    )
    return app, session


def test_typing_past_the_idle_limit_still_submits_the_request(qapp, backdrop, pump) -> None:
    app, session = idle_app(backdrop)
    app.show_bar()

    for character in "open the settings":
        QTest.keyClicks(app.pill._field, character)
        pump(0.02)
        assert app.pill.is_collapsed is False
    QTest.keyClick(app.pill._field, Qt.Key.Key_Return)

    assert session.submitted_text == ["open the settings"]
    app.close()


def test_unsent_text_keeps_the_bar_open_after_the_focus_left(qapp, backdrop, pump) -> None:
    app, _session = idle_app(backdrop)
    app.pill._field.setText("open the")
    app.pill._field.clearFocus()
    pump(0.1)
    assert app.pill.is_collapsed is False

    app.pill._field.clear()
    pump(0.1)
    assert app.pill.is_collapsed is True
    app.close()


def test_the_bar_stays_open_under_the_mouse(qapp, backdrop, pump) -> None:
    app, _session = make_app(backdrop)
    pump(0.05)
    QCursor.setPos(app.pill._bar.mapToGlobal(app.pill._bar.rect().center()))
    pump(0.05)
    app._idle_timer.setInterval(10)
    pump(0.1)
    assert app.pill.is_collapsed is False

    QCursor.setPos(0, 239)
    pump(0.1)
    assert app.pill.is_collapsed is True
    app.close()


def test_an_open_question_keeps_the_bar_open(qapp, backdrop, pump) -> None:
    app, session = idle_app(backdrop)
    session.emit(
        "confirm.request", response_id="r1", prompt="Send it?", options=["Allow", "Deny"]
    )
    session.emit("input_audio.speech_stopped", item_id="i1")
    wait_for(
        lambda: app.pill.reply.confirm is not None
        and app.pill.is_collapsed is False,
        pump,
        "open question was not shown",
    )

    assert app.pill.is_collapsed is False
    assert app.pill.reply.confirm is not None
    app.close()


def test_a_question_answered_by_voice_closes_its_card(qapp, backdrop, pump) -> None:
    app, session = idle_app(backdrop)
    session.emit(
        "confirm.request", response_id="r1", prompt="Send it?", options=["Allow", "Deny"]
    )
    wait_for(lambda: app.pill.reply.confirm is not None, pump, "question was not shown")

    # A closed event for another question leaves this card alone.
    session.emit("confirm.closed", response_id="r9", choice="Allow")
    pump(0.05)
    assert app.pill.reply.confirm is not None
    assert app.pill.reply.confirm.response_id == "r1"

    session.emit("confirm.closed", response_id="r1", choice="Allow")
    wait_for(lambda: app.pill.reply.confirm is None, pump, "answered card stayed open")
    assert app.pill.reply.confirm is None

    # A later question still opens, and its buttons still answer.
    session.emit(
        "confirm.request", response_id="r2", prompt="Delete it?", options=["Allow", "Deny"]
    )
    wait_for(lambda: app.pill.reply.confirm is not None, pump, "next question was not shown")
    assert app.pill.reply.confirm is not None
    app.pill.reply.confirm.buttons[1].click()
    assert session.confirm_answers[-1] == ("r2", "Deny")
    app.close()


def test_an_answer_stays_until_its_own_time_is_over(qapp, backdrop, pump) -> None:
    app, session = idle_app(backdrop)
    session.emit("response.created", response_id="r1", item_id="i1", route="answer")
    session.emit("response.text.done", response_id="r1", text="Four.")
    session.emit("response.done", response_id="r1", status="completed")
    pump(0.1)
    assert app.pill.reply.isVisible()

    app.pill.reply.retention_timer.setInterval(1)
    app.pill.reply.retention_timer.start()
    pump(0.6)
    assert app.pill.is_collapsed is True
    app.close()


def test_instance_show_brings_the_pill_forward(qapp, backdrop, pump) -> None:
    bus = ApplicationEventBus()
    session = FakeSession()
    pill = Pill()
    app = OverlayApp(
        session,
        pill=pill,
        pointer=PointerOverlay(screens=[FakeScreen()], parent=backdrop),
        application_bus=bus,
        hotkeys_factory=FakeHotkeys,
    )
    app.start()
    pill.hide()

    bus.emit("instance.show")
    pump(0.05)

    assert pill.isVisible()
    assert pill._field.hasFocus()

    bus.emit("instance.stop")
    pump(0.05)

    assert session.stop_count == 1


def test_explicit_locale_overrides_system_locale_across_overlay_surfaces(
    qapp, backdrop, monkeypatch
) -> None:
    monkeypatch.setattr(strings, "system_locale", lambda: "en")
    session = FakeSession()
    app_de = OverlayApp(
        session,
        pill=Pill(palette=theme.Palette.for_mode("dark")),
        pointer=PointerOverlay(screens=[FakeScreen()], parent=backdrop),
        hotkeys_factory=FakeHotkeys,
        locale="de-DE",
    )
    assert app_de.locale == "de"
    assert app_de.tray.show_action.text() == strings.text("de", "show_bar")
    assert app_de.pill.layoutDirection() is Qt.LayoutDirection.LeftToRight
    app_de.close()

    app_ar = OverlayApp(
        FakeSession(),
        pill=Pill(palette=theme.Palette.for_mode("dark")),
        pointer=PointerOverlay(screens=[FakeScreen()], parent=backdrop),
        hotkeys_factory=FakeHotkeys,
        locale="ar",
    )
    assert app_ar.locale == "ar"
    assert app_ar.pill.layoutDirection() is Qt.LayoutDirection.RightToLeft
    assert app_ar.tray.menu.layoutDirection() is Qt.LayoutDirection.RightToLeft
    assert all(
        layer.layoutDirection() is Qt.LayoutDirection.RightToLeft for layer in app_ar.pointer.layers
    )
    app_ar.close()

    app_auto = OverlayApp(
        FakeSession(),
        pill=Pill(palette=theme.Palette.for_mode("dark")),
        pointer=PointerOverlay(screens=[FakeScreen()], parent=backdrop),
        hotkeys_factory=FakeHotkeys,
        locale="auto",
    )
    assert app_auto.locale == "en"
    app_auto.close()


def test_run_up_forwards_configured_language_to_overlay(monkeypatch) -> None:
    from localdive import api
    from localdive.overlay import app as overlay_app
    from localdive.session import duplex

    captured: dict[str, object] = {}

    class StubApp:
        def setQuitOnLastWindowClosed(self, value: bool) -> None:
            pass

        def setApplicationName(self, name: str) -> None:
            pass

        def exec(self) -> int:
            return 0

    class StubOverlay:
        def __init__(self, session, **kwargs) -> None:
            captured.update(kwargs)
            self.pointer = object()

        def start(self) -> None:
            pass

        def close(self) -> None:
            pass

    monkeypatch.setattr(overlay_app.QApplication, "instance", staticmethod(lambda: StubApp()))
    monkeypatch.setattr(duplex, "create_local_session", lambda config: FakeSession())
    monkeypatch.setattr(overlay_app, "OverlayApp", StubOverlay)
    monkeypatch.setattr(overlay_app, "SessionOverlay", lambda pointer, parent=None: object())
    monkeypatch.setattr(api, "attach_overlay", lambda overlay: None)

    assert overlay_app.run_up({"language": "de"}) == 0
    assert captured["locale"] == "de"
    assert overlay_app.run_up({"language": ""}) == 0
    assert captured["locale"] is None
