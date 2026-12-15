import threading

import pytest
from PySide6.QtCore import QPoint, QRect

from localdive.events import EventBus
from localdive.interfaces import Point
from localdive.overlay import theme
from localdive.overlay.app import (
    DEFAULT_CURSOR_SPEED,
    OverlayApp,
    OverlayController,
    merge_config,
    parse_point,
)
from localdive.overlay.pill import Pill
from localdive.overlay.pointer import PointerOverlay


class FakeScreen:
    def __init__(self, name: str = "screen", x: int = 0) -> None:
        self._name = name
        self._x = x

    def name(self) -> str:
        return self._name

    def geometry(self) -> QRect:
        return QRect(self._x, 0, 800, 240)


class FakeRunner:
    def __init__(self, bus: EventBus) -> None:
        self.bus = bus
        self.calls: list[dict] = []

    def __call__(self, **kwargs) -> dict:
        self.calls.append(kwargs)
        self.bus.emit("status", text="Clicking Send")
        self.bus.emit("done", summary="Opened settings")
        return {}


class FakeSession:
    def __init__(self) -> None:
        self.started = False
        self.closed = False
        self.task_running = False
        self.presses = 0
        self.releases = 0

    def start(self) -> None:
        self.started = True

    def close(self) -> None:
        self.closed = True

    def press(self) -> None:
        self.presses += 1

    def release(self) -> None:
        self.releases += 1

    def is_stop_phrase(self, text: str) -> bool:
        return text.strip().lower() == "stop"


class FakeHotkeys:
    def __init__(self) -> None:
        self.started = False
        self.stopped = False

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True


def wait_until(pump, condition, timeout: float = 3.0) -> None:
    """Pump Qt events until a worker thread or a queued signal has done its part."""
    steps = int(timeout / 0.02)
    for _ in range(steps):
        if condition():
            return
        pump(0.02)
    assert condition()


@pytest.fixture
def reduced() -> None:
    theme.set_reduced_motion(True)
    yield
    theme.set_reduced_motion(None)


def test_merge_config_puts_defaults_under_the_given_values() -> None:
    merged = merge_config({"mode": "show", "voice": {"stt": "multilingual"}})

    assert merged["mode"] == "show"
    assert merged["cursor_speed"] == DEFAULT_CURSOR_SPEED
    assert merged["voice"]["stt"] == "multilingual"
    assert merged["hotkeys"] == {}
    assert merge_config(None)["mode"] == "do"


def test_parse_point_accepts_every_documented_shape() -> None:
    point = Point(10, 20, box=(5, 15, 40, 60), note="Send")

    assert parse_point({"point": point}) == (10, 20, "Send", (5, 15, 40, 60))
    assert parse_point({"point": (3, 4), "label": "here"}) == (3, 4, "here", None)
    assert parse_point({"point": {"x": 7, "y": 8, "box": (1, 2, 3, 4)}}) == (
        7,
        8,
        "",
        (1, 2, 3, 4),
    )
    assert parse_point({"x": 1, "y": 2, "note": "there"}) == (1, 2, "there", None)

    with pytest.raises(ValueError):
        parse_point({"nothing": True})


@pytest.fixture
def controller(qapp, backdrop, reduced):
    bus = EventBus()
    pill = Pill(backdrop, window=False)
    pill.show()
    pointer = PointerOverlay(screens=[FakeScreen()], parent=backdrop)
    controller = OverlayController(pill, pointer, bus=bus)
    controller.attach()
    yield controller
    controller.detach()


def test_bus_events_reach_the_widgets(controller: OverlayController, pump) -> None:
    controller.bus.emit("status", text="Thinking")
    controller.bus.emit("transcript", text="open the settings")
    controller.bus.emit("point", point=Point(120, 130, note="Send"))
    pump(0.1)

    layer = controller.pointer.layers[0]
    assert controller.pill.status == "Thinking"
    assert controller.pill._transcript.text() == "open the settings"
    assert layer._ring == QPoint(120, 130)
    assert layer._label == "Send"
    assert layer.isVisible()


def test_bus_point_with_separate_coordinates_and_a_box(
    controller: OverlayController, pump
) -> None:
    controller.bus.emit("point", x=150, y=160, label="Button", box=(140, 150, 200, 190))
    pump(0.1)

    layer = controller.pointer.layers[0]
    assert layer._ring == QPoint(150, 160)
    assert layer._box is not None


def test_confirm_request_through_the_bus(controller: OverlayController, pump) -> None:
    replies: list[bool] = []
    controller.bus.on("confirm_reply", lambda allowed=False, **_: replies.append(allowed))

    controller.bus.emit("confirm_request", prompt="Send the message?")
    pump(0.1)
    assert controller.card is not None
    assert controller.answer_confirm("yes") is True
    pump(0.1)

    assert replies == [True]
    assert controller.card is None


def test_ask_confirm_from_a_worker_thread(controller: OverlayController, pump) -> None:
    controller.confirm_timeout = 5.0
    results: list[bool] = []
    worker = threading.Thread(target=lambda: results.append(controller.ask_confirm("Send?")))
    worker.start()

    for _ in range(50):
        if controller.card is not None:
            break
        pump(0.02)
    assert controller.card is not None
    controller.card.allow()
    worker.join(2.0)

    assert results == [True]


def test_hide_for_capture_hides_and_restores_once(controller: OverlayController) -> None:
    controller.pill.show()
    controller.pointer.show_point(100, 100)
    assert controller.pill.isVisible()

    controller.hide_for_capture(True)
    controller.hide_for_capture(True)
    assert not controller.pill.isVisible()
    assert not controller.pointer.layers[0].isVisible()

    controller.hide_for_capture(False)
    assert controller.pill.isVisible()
    assert controller.pointer.layers[0].isVisible()


def test_overlay_app_runs_a_task_and_reports_it(qapp, reduced, pump) -> None:
    bus = EventBus()
    runner = FakeRunner(bus)
    session = FakeSession()
    hotkeys = FakeHotkeys()
    app = OverlayApp(
        {"voice": {"enabled": True}, "reduced_motion": True},
        bus=bus,
        run_task=runner,
        voice_factory=lambda config, controller: session,
        hotkeys_factory=lambda config, overlay: hotkeys,
    )
    app.start()
    wait_until(pump, lambda: session.started and hotkeys.started and app.session is session)

    bus.emit("transcript", text="open the settings", final=True)
    wait_until(pump, lambda: bool(runner.calls) and app._pill.status == "Done")

    assert runner.calls[0]["goal"] == "open the settings"
    assert runner.calls[0]["mode"] == "do"
    assert runner.calls[0]["max_steps"] == 25
    assert app._pill.status == "Done"

    app.request_ptt(True)
    app.request_ptt(False)
    assert (session.presses, session.releases) == (1, 1)

    app._pill.set_mode("show")
    pump(0.05)
    assert app.config["mode"] == "show"

    app.close()
    assert session.closed is True
    assert hotkeys.stopped is True


def test_a_stop_word_does_not_start_a_task(qapp, reduced, pump) -> None:
    bus = EventBus()
    runner = FakeRunner(bus)
    app = OverlayApp(
        {"voice": {"enabled": False}, "reduced_motion": True},
        bus=bus,
        run_task=runner,
        hotkeys_factory=lambda config, overlay: FakeHotkeys(),
    )
    app.start()
    pump(0.1)

    bus.emit("transcript", text="stop", final=True)
    pump(0.1)

    assert runner.calls == []
    app.close()


def test_stop_button_and_stop_event_change_the_status(qapp, reduced, pump) -> None:
    bus = EventBus()
    app = OverlayApp(
        {"voice": {"enabled": False}, "reduced_motion": True},
        bus=bus,
        run_task=lambda **kwargs: {},
        hotkeys_factory=lambda config, overlay: FakeHotkeys(),
    )
    app.start()
    pump(0.1)

    app._pill._stop.click()
    pump(0.05)
    assert app._pill.status == "Stopping"

    bus.emit("error", message="no screen")
    pump(0.05)
    assert app._pill.status == "Error: no screen"
    app.close()


def test_missing_voice_is_reported_in_the_pill(qapp, reduced, pump) -> None:
    bus = EventBus()

    def broken_voice(config, controller):
        raise RuntimeError("no microphone")

    app = OverlayApp(
        {"voice": {"enabled": True}, "reduced_motion": True},
        bus=bus,
        run_task=lambda **kwargs: {},
        voice_factory=broken_voice,
        hotkeys_factory=lambda config, overlay: FakeHotkeys(),
    )
    app.start()
    wait_until(pump, lambda: app._pill.status.startswith("Error: voice unavailable"))
    app.close()
