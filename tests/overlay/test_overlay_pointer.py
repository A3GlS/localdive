import sys
from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QAbstractAnimation, QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest

from localdive.overlay import theme
from localdive.overlay.pointer import PointerLayer, PointerOverlay, exclude_from_capture


class FakeScreen:
    def __init__(self, name: str, geometry: QRect, dpr: float = 1.0) -> None:
        self._name = name
        self._geometry = QRect(geometry)
        self._dpr = dpr

    def name(self) -> str:
        return self._name

    def geometry(self) -> QRect:
        return QRect(self._geometry)

    def devicePixelRatio(self) -> float:
        return self._dpr


@pytest.fixture
def screens() -> list[FakeScreen]:
    return [
        FakeScreen("left", QRect(0, 0, 400, 240)),
        FakeScreen("right", QRect(400, 0, 400, 240), 2.0),
    ]


@pytest.fixture
def overlay(qapp, backdrop, screens) -> PointerOverlay:
    theme.set_reduced_motion(True)
    result = PointerOverlay(screens=screens, parent=backdrop)
    yield result
    theme.set_reduced_motion(None)


def test_global_physical_points_route_across_two_hidpi_screens(overlay: PointerOverlay) -> None:
    layer = overlay.show_point(800, 120, "Send")

    assert layer is overlay.layers[1]
    assert layer.screen_name == "right"
    assert layer.device_pixel_ratio == 2.0
    assert layer.physical_geometry == QRect(400, 0, 800, 480)
    assert layer._ring == QPoint(200, 60)
    assert layer.geometry() == QRect(400, 0, 400, 240)


def test_pointer_clears_the_previous_screen(overlay: PointerOverlay) -> None:
    left = overlay.show_point(100, 100, "First")
    right = overlay.show_point(800, 120, "Second")

    assert left is not None and right is not None
    assert left._ring is None
    assert not left.isVisible()
    assert right.isVisible()


def test_pointer_hide_clears_every_layer(overlay: PointerOverlay) -> None:
    overlay.show_point(800, 120, "Send")
    overlay.hide()

    assert all(layer._ring is None and not layer.isVisible() for layer in overlay.layers)


def test_layer_is_click_through_and_paints_the_ring(qapp, backdrop, screens) -> None:
    layer = PointerLayer(screens[0], parent=backdrop)
    layer.show_point(100, 100, "Send")
    image = layer.grab().toImage()

    assert layer.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    assert image.pixelColor(100 - theme.RING_RADIUS, 100).alpha() > 0
    assert image.pixelColor(5, 200).alpha() == 0


@pytest.mark.parametrize(
    ("platform", "bypasses"), [("xcb", True), ("windows", False), ("cocoa", False)]
)
def test_layer_has_no_window_manager_frame_on_x11(
    qapp, screens, monkeypatch, platform, bypasses
) -> None:
    """openbox and xfwm4 put a frame around a managed window, and that frame takes the clicks."""
    monkeypatch.setattr(QGuiApplication, "platformName", staticmethod(lambda: platform))
    flags = PointerLayer(screens[0]).windowFlags()

    assert bool(flags & Qt.WindowType.BypassWindowManagerHint) is bypasses
    assert flags & Qt.WindowType.WindowTransparentForInput


@pytest.mark.parametrize(("platform", "raises"), [("xcb", 2), ("windows", 0), ("cocoa", 0)])
def test_every_mark_comes_to_the_front_on_x11_only(
    qapp, screens, monkeypatch, platform, raises
) -> None:
    """Nothing else keeps an unmanaged window on top. On macOS raising would take the focus."""
    monkeypatch.setattr(QGuiApplication, "platformName", staticmethod(lambda: platform))
    # The faked platform name would send the offscreen window id to the native capture API.
    monkeypatch.setattr("localdive.overlay.pointer.exclude_from_capture", lambda widget: False)
    raised: list[bool] = []
    monkeypatch.setattr(PointerLayer, "raise_", lambda self: raised.append(self.isVisible()))
    layer = PointerLayer(screens[0])
    layer.show_point(100, 100, "Send")
    layer.show_point(200, 100, "Save")
    layer.clear()

    assert raised == [True] * raises


def test_pointer_callout_prefers_the_reading_start_side(qapp, backdrop, screens) -> None:
    layer = PointerLayer(screens[0], parent=backdrop)
    anchor = QPoint(200, 120)

    ltr_box, _ = layer._callout_geometry(anchor, "Send")
    layer.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    rtl_box, _ = layer._callout_geometry(anchor, "إرسال")

    assert ltr_box.left() > anchor.x()
    assert rtl_box.right() < anchor.x()


@pytest.fixture
def motion() -> Iterator[None]:
    """Run the animations. The overlay fixture switches them off."""
    theme.set_reduced_motion(False)
    yield
    theme.set_reduced_motion(None)


@pytest.fixture
def reduced_motion() -> Iterator[None]:
    theme.set_reduced_motion(True)
    yield
    theme.set_reduced_motion(None)


def _is_between(point: QPointF, start: QPoint, target: QPoint) -> bool:
    return start.x() < point.x() < target.x() and start.y() < point.y() < target.y()


def _ghost_path_while_gliding(layer: PointerLayer) -> list[QPointF]:
    """The ghost position at every event loop pass until the running glide ends."""
    glide = layer._glide
    assert glide is not None
    path = []
    while glide.state() is QAbstractAnimation.State.Running:
        QTest.qWait(10)
        path.append(QPointF(layer._ghost))
    return path


def _ghost_partway(layer: PointerLayer, start: QPoint, target: QPoint) -> QPointF | None:
    """The ghost position once it lies between the two points, or None if the glide ends first."""
    glide = layer._glide
    assert glide is not None
    while glide.state() is QAbstractAnimation.State.Running:
        QTest.qWait(10)
        ghost = QPointF(layer._ghost)
        if _is_between(ghost, start, target):
            return ghost
    return None


def test_ghost_glides_from_its_start_towards_its_target(qapp, backdrop, screens, motion) -> None:
    layer = PointerLayer(screens[0], parent=backdrop)
    start, target = QPoint(40, 60), QPoint(340, 180)
    layer.glide_to(start.x(), start.y(), 0)
    layer.glide_to(target.x(), target.y(), 120)
    path = _ghost_path_while_gliding(layer)

    assert any(_is_between(p, start, target) for p in path), (len(path), path[0], path[-1])


def test_ghost_ends_on_its_target_before_it_reports_that_it_finished(
    qapp, backdrop, screens, motion
) -> None:
    layer = PointerLayer(screens[0], parent=backdrop)
    finished: list[QPointF] = []
    layer.glide_finished.connect(lambda: finished.append(QPointF(layer._ghost)))
    layer.glide_to(340, 180, 120)
    _ghost_path_while_gliding(layer)

    assert layer._ghost == QPointF(340, 180)
    assert finished == [QPointF(340, 180)]


def test_glide_started_midway_picks_the_ghost_up_where_it_is(
    qapp, backdrop, screens, motion
) -> None:
    layer = PointerLayer(screens[0], parent=backdrop)
    start, target, detour = QPoint(40, 60), QPoint(340, 180), QPoint(60, 200)
    layer.glide_to(start.x(), start.y(), 0)
    layer.glide_to(target.x(), target.y(), 120)
    partway = _ghost_partway(layer, start, target)
    assert partway is not None

    layer.glide_to(detour.x(), detour.y(), 120)

    assert layer._ghost == partway
    path = _ghost_path_while_gliding(layer)
    assert all(
        min(partway.x(), detour.x()) <= p.x() <= max(partway.x(), detour.x())
        and partway.y() <= p.y() <= detour.y()
        for p in path
    ), path
    assert path[-1] == QPointF(detour)


def test_glide_started_right_after_a_finished_one_keeps_the_ghost_visible(
    qapp, backdrop, screens, motion
) -> None:
    fade_out_ms = theme.GHOST_LINGER_MS + theme.GHOST_FADE_MS
    layer = PointerLayer(screens[0], parent=backdrop)
    layer.glide_to(340, 180, 120)
    _ghost_path_while_gliding(layer)
    layer.glide_to(40, 60, fade_out_ms + 100)
    glide = layer._glide
    assert glide is not None
    alphas: list[float] = []
    while glide.state() is QAbstractAnimation.State.Running:
        QTest.qWait(10)
        alphas.append(layer._ghost_alpha)

    dimmed = sum(alpha < 1.0 for alpha in alphas)
    assert alphas and dimmed == 0, (len(alphas), dimmed)
    QTest.qWait(fade_out_ms + 100)
    assert layer._ghost_alpha == 0.0


def test_reduced_motion_puts_the_ghost_on_the_target_at_once(
    qapp, backdrop, screens, reduced_motion
) -> None:
    layer = PointerLayer(screens[0], parent=backdrop)
    finished: list[QPointF] = []
    layer.glide_finished.connect(lambda: finished.append(QPointF(layer._ghost)))
    layer.glide_to(340, 180, 120)

    assert layer._ghost == QPointF(340, 180)
    assert layer._glide is None
    assert finished == [QPointF(340, 180)]
    QTest.qWait(200)
    assert layer._ghost == QPointF(340, 180)


def test_hide_for_capture_restores_only_visible_layers(overlay: PointerOverlay) -> None:
    visible = overlay.show_point(800, 120)
    overlay.hide_for_capture(True)
    overlay.hide_for_capture(False)

    assert visible is not None and visible.isVisible()
    assert not overlay.layers[0].isVisible()


def test_without_native_windows_no_number_is_used_as_an_address(qapp, monkeypatch) -> None:
    used = []
    monkeypatch.setattr(sys, "platform", "darwin")
    fake = SimpleNamespace(objc_object=lambda c_void_p: used.append(c_void_p))
    monkeypatch.setitem(sys.modules, "objc", fake)
    monkeypatch.setitem(sys.modules, "AppKit", SimpleNamespace(NSWindowSharingNone=0))
    monkeypatch.setattr(QGuiApplication, "platformName", lambda: "offscreen")

    assert exclude_from_capture(SimpleNamespace(winId=lambda: 7)) is False
    assert used == []
