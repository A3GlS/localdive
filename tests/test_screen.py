import base64
from io import BytesIO

import pytest
from PIL import Image

from localdive.perception import screen
from localdive.perception.screen import MSSScreen, downscale, png_base64
from localdive.perception.windows import NoWindows, Window


class FakeCapture:
    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.rgb = b"\xff" * width * height * 3


class FakeMSS:
    def __init__(self) -> None:
        self.monitors = [
            {"left": 0, "top": 0, "width": 3840, "height": 1080},
            {"left": 0, "top": 0, "width": 1920, "height": 1080},
            {"left": 1920, "top": 0, "width": 1920, "height": 1080},
        ]
        self.grabbed: dict[str, int] | None = None

    def grab(self, area: dict[str, int]) -> FakeCapture:
        self.grabbed = area
        return FakeCapture(area["width"] * 2, area["height"] * 2)


def test_capture_monitor_under_cursor_with_retina_scale() -> None:
    backend = FakeMSS()
    shot = MSSScreen(backend=backend, cursor=lambda: (2000, 100)).capture()

    assert shot.monitor == 2
    assert shot.origin == (3840, 0)
    assert shot.scale == 2.0
    assert shot.image.size == (3840, 2160)
    assert backend.grabbed == backend.monitors[2]


def test_capture_specific_monitor_and_invalid_monitor() -> None:
    backend = FakeMSS()
    screen_client = MSSScreen(backend=backend, cursor=lambda: (0, 0))

    assert screen_client.capture(1).origin == (0, 0)
    with pytest.raises(ValueError, match="Monitor"):
        screen_client.capture(3)


def test_downscale_returns_model_coordinate_factor() -> None:
    source = Image.new("RGB", (2000, 1000))
    scaled, factor = downscale(source, 1000)

    assert scaled.size == (1000, 500)
    assert factor == 0.5
    assert downscale(scaled, 1000)[1] == 1.0


def test_png_base64_round_trip() -> None:
    encoded = png_base64(Image.new("RGB", (2, 3), "blue"))
    decoded = Image.open(BytesIO(base64.b64decode(encoded)))

    assert decoded.size == (2, 3)
    assert decoded.format == "PNG"


def test_active_window_is_the_window_to_work_in(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeWindows:
        def target(self) -> Window | None:
            return Window(7, "Letter", "Editor", 12)

    monkeypatch.setattr(screen, "make_windows", FakeWindows)

    assert screen.active_window() == screen.WindowInfo(title="Letter", app="Editor")


def test_active_window_is_empty_when_no_window_can_be_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class LostDisplay:
        def target(self) -> Window | None:
            raise OSError("the connection was lost")

    monkeypatch.setattr(screen, "make_windows", lambda: NoWindows("no display"))
    assert screen.active_window() == screen.WindowInfo()

    monkeypatch.setattr(screen, "make_windows", LostDisplay)
    assert screen.active_window() == screen.WindowInfo()
