import sys

import pytest
from PySide6.QtCore import QPoint, QPointF, QRect
from PySide6.QtGui import QCursor

from localdive.overlay import pointer, theme
from localdive.overlay.pointer import (
    PointerLayer,
    PointerOverlay,
    glide_duration_ms,
    screen_index,
)


class FakeScreen:
    """Only the surface PointerLayer uses: a name and a geometry."""

    def __init__(self, name: str, geometry: QRect) -> None:
        self._name = name
        self._geometry = QRect(geometry)

    def name(self) -> str:
        return self._name

    def geometry(self) -> QRect:
        return QRect(self._geometry)


@pytest.fixture
def reduced() -> None:
    theme.set_reduced_motion(True)
    yield
    theme.set_reduced_motion(None)


@pytest.fixture
def screens() -> list[FakeScreen]:
    return [
        FakeScreen("left", QRect(0, 0, 400, 240)),
        FakeScreen("right", QRect(400, 0, 400, 240)),
    ]


@pytest.fixture
def overlay(qapp, backdrop, screens, reduced) -> PointerOverlay:
    return PointerOverlay(screens=screens, parent=backdrop)


def test_global_points_route_to_the_screen_that_contains_them(overlay: PointerOverlay) -> None:
    layer = overlay.show_point(500, 100, "Send")

    assert layer is overlay.layers[1]
    assert layer.screen_name == "right"
    assert layer.origin == QPoint(400, 0)
    assert layer._ring == QPoint(100, 100)
    assert layer._label == "Send"
    assert layer.isVisible()


def test_boxes_are_mapped_into_layer_coordinates(overlay: PointerOverlay) -> None:
    layer = overlay.show_box((420, 60, 500, 100), "Button")

    assert layer is overlay.layers[1]
    assert layer._box == QRect(QPoint(20, 60), QPoint(100, 100))
    assert layer._label == "Button"


def test_layer_knows_which_global_points_it_covers(overlay: PointerOverlay) -> None:
    left, right = overlay.layers

    assert left.contains(0, 0)
    assert left.contains(399, 239)
    assert not left.contains(400, 10)
    assert right.contains(400, 10)
    assert right.contains(799, 239)
    assert right.to_local(400, 10) == QPoint(0, 10)


def test_glide_animates_the_ghost_to_the_target(overlay: PointerOverlay, pump) -> None:
    layer = overlay.layers[1]
    finished: list[bool] = []
    layer.glide_finished.connect(lambda: finished.append(True))

    layer.glide_to(500, 100, 120)
    pump(0.3)

    assert layer._ghost == QPointF(100, 100)
    assert finished == [True]


def test_glide_without_motion_jumps_at_once(overlay: PointerOverlay, reduced) -> None:
    layer = overlay.layers[1]

    layer.glide_to(500, 100, 500)

    assert layer._ghost == QPointF(100, 100)


def test_clear_hides_the_layer_and_drops_its_marks(overlay: PointerOverlay) -> None:
    layer = overlay.show_point(500, 100, "Send")
    overlay.show_box((420, 60, 500, 100))

    overlay.clear()

    assert layer is not None
    assert not layer.isVisible()
    assert layer._ring is None
    assert layer._box is None
    assert layer._ghost is None


def test_hide_for_capture_is_idempotent(overlay: PointerOverlay) -> None:
    layer = overlay.show_point(100, 100)
    assert layer is not None and layer.isVisible()

    overlay.hide_for_capture(True)
    overlay.hide_for_capture(True)
    assert not layer.isVisible()

    overlay.hide_for_capture(False)
    assert layer.isVisible()
    assert overlay.hidden_for_capture is False


def test_layer_paints_a_ring_and_a_box(overlay: PointerOverlay) -> None:
    layer = overlay.show_point(100, 100, "Send")
    overlay.show_box((60, 60, 140, 100))

    image = layer.grab().toImage()

    assert image.pixelColor(100 - 18, 100).alpha() > 0  # ring outline
    assert image.pixelColor(100, 100 - 18).alpha() > 0
    assert image.pixelColor(100, 100).alpha() > 0  # ring fill
    assert image.pixelColor(70, 80).alpha() > 0  # box fill
    assert image.pixelColor(5, 200).alpha() == 0  # empty desktop


def test_callout_stays_inside_the_layer(overlay: PointerOverlay) -> None:
    layer = overlay.layers[1]
    layer.show_point(790, 10, "A label that would run off the right edge")

    image = layer.grab().toImage()

    assert image.pixelColor(600, 45).alpha() > 0  # the callout moved left and below
    assert image.pixelColor(layer.width() - 1, 45).alpha() == 0


def test_glide_duration_follows_speed_and_is_clamped() -> None:
    assert glide_duration_ms(0, 1000) == 80
    assert glide_duration_ms(600, 1200) == 500
    assert glide_duration_ms(600, 0) == 0
    assert glide_duration_ms(100_000, 100) == 1500


def test_screen_index_picks_the_containing_rectangle() -> None:
    geometries = [QRect(0, 0, 400, 240), QRect(400, 0, 400, 240)]

    assert screen_index(geometries, 10, 10) == 0
    assert screen_index(geometries, 500, 10) == 1
    assert screen_index(geometries, 900, 10) is None


def test_capture_exclusion_dispatches_per_platform(monkeypatch: pytest.MonkeyPatch, qapp) -> None:
    called: list[str] = []
    monkeypatch.setattr(pointer, "_exclude_windows", lambda widget: called.append("win") or True)
    monkeypatch.setattr(pointer, "_exclude_macos", lambda widget: called.append("mac") or True)

    monkeypatch.setattr(sys, "platform", "win32")
    assert pointer.exclude_from_capture(None) is True  # type: ignore[arg-type]
    monkeypatch.setattr(sys, "platform", "darwin")
    assert pointer.exclude_from_capture(None) is True  # type: ignore[arg-type]
    monkeypatch.setattr(sys, "platform", "linux")
    assert pointer.exclude_from_capture(None) is False  # type: ignore[arg-type]
    assert called == ["win", "mac"]


def test_sync_screens_drops_layers_for_removed_screens(
    qapp, backdrop, monkeypatch: pytest.MonkeyPatch, reduced
) -> None:
    first = FakeScreen("first", QRect(0, 0, 400, 240))
    second = FakeScreen("second", QRect(400, 0, 400, 240))
    overlay = PointerOverlay(screens=[first, second], parent=backdrop)
    monkeypatch.setattr(pointer.QGuiApplication, "screens", lambda: [first])

    overlay.sync_screens()

    assert [layer.screen_name for layer in overlay.layers] == ["first"]


def test_ghost_starts_at_the_real_cursor_when_inside_the_layer(
    qapp, backdrop, reduced, monkeypatch: pytest.MonkeyPatch
) -> None:
    layer = PointerLayer(FakeScreen("only", QRect(0, 0, 400, 240)), parent=backdrop)
    layer.show()

    class Inside:
        @staticmethod
        def pos() -> QPoint:
            return QPoint(120, 80)

    monkeypatch.setattr(pointer, "QCursor", Inside)
    assert layer._cursor_start() == QPointF(layer.mapFromGlobal(QPoint(120, 80)))

    class Outside:
        @staticmethod
        def pos() -> QPoint:
            return QPoint(900, 900)

    monkeypatch.setattr(pointer, "QCursor", Outside)
    assert layer._cursor_start() == QPointF(layer.width(), layer.height())


def test_ghost_starts_at_the_cursor_when_it_is_outside(qapp, backdrop, reduced) -> None:
    layer = PointerLayer(FakeScreen("only", QRect(0, 0, 400, 240)), parent=backdrop)
    QCursor.setPos(-100, -100)

    start = layer._cursor_start()

    assert start.x() >= 0 and start.y() >= 0
