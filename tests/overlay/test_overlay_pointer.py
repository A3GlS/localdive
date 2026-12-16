import sys
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QGuiApplication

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
    # The window is offscreen whatever the name says, so it has no native window to protect.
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
