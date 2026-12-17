import base64
import ctypes
import sys
from io import BytesIO
from types import ModuleType, SimpleNamespace

import pytest
from PIL import Image

from localdive.grounding.answer import point_from
from localdive.grounding.grounder import close_up
from localdive.perception import screen
from localdive.perception.screen import MSSScreen, downscale, png_base64
from localdive.perception.windows import NoWindows, Window


class FakeCapture:
    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.rgb = b"\xff" * width * height * 3


class FakeMSS:
    def __init__(
        self,
        monitors: list[dict[str, int]] | None = None,
        scale: float = 2.0,
    ) -> None:
        self.monitors = monitors or [
            {"left": 0, "top": 0, "width": 3840, "height": 1080},
            {"left": 0, "top": 0, "width": 1920, "height": 1080},
            {"left": 1920, "top": 0, "width": 1920, "height": 1080},
        ]
        self.scale = scale
        self.grabbed: dict[str, int] | None = None

    def grab(self, area: dict[str, int]) -> FakeCapture:
        self.grabbed = area
        return FakeCapture(round(area["width"] * self.scale), round(area["height"] * self.scale))


def test_macos_cursor_position_does_not_use_pynput(monkeypatch: pytest.MonkeyPatch) -> None:
    quartz = ModuleType("Quartz")
    quartz.CGEventCreate = lambda source: object()
    quartz.CGEventGetLocation = lambda event: SimpleNamespace(x=123.4, y=567.6)
    pynput_mouse = ModuleType("pynput.mouse")

    def controller() -> None:
        raise AssertionError("pynput takes keyboard focus on macOS")

    pynput_mouse.Controller = controller
    monkeypatch.setattr(screen.sys, "platform", "darwin")
    monkeypatch.setitem(sys.modules, "Quartz", quartz)
    monkeypatch.setitem(sys.modules, "pynput.mouse", pynput_mouse)

    assert screen._cursor_position() == (123, 568)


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


def test_enable_dpi_awareness_calls_shcore_on_windows_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[int] = []
    windll = SimpleNamespace(shcore=SimpleNamespace(SetProcessDpiAwareness=calls.append))
    monkeypatch.setattr(ctypes, "windll", windll, raising=False)

    monkeypatch.setattr(screen.sys, "platform", "linux")
    screen.enable_dpi_awareness()
    assert calls == []

    monkeypatch.setattr(screen.sys, "platform", "win32")
    screen.enable_dpi_awareness()
    assert calls == [2]


def test_enable_dpi_awareness_ignores_missing_or_denied_shcore(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def denied(_level: int) -> None:
        raise OSError("already set")

    monkeypatch.setattr(screen.sys, "platform", "win32")
    monkeypatch.setattr(
        ctypes,
        "windll",
        SimpleNamespace(shcore=SimpleNamespace(SetProcessDpiAwareness=denied)),
        raising=False,
    )
    screen.enable_dpi_awareness()

    monkeypatch.setattr(ctypes, "windll", SimpleNamespace(), raising=False)
    screen.enable_dpi_awareness()


def test_windows_dpi_aware_capture_reports_scale_one(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[int] = []
    monkeypatch.setattr(screen.sys, "platform", "win32")
    monkeypatch.setattr(
        ctypes,
        "windll",
        SimpleNamespace(shcore=SimpleNamespace(SetProcessDpiAwareness=calls.append)),
        raising=False,
    )
    backend = FakeMSS(
        monitors=[
            {"left": 0, "top": 0, "width": 2560, "height": 1440},
            {"left": 0, "top": 0, "width": 2560, "height": 1440},
        ],
        scale=1.0,
    )

    shot = MSSScreen(backend=backend, cursor=lambda: (1280, 720)).capture()

    assert calls == [2]
    assert shot.monitor == 1
    assert shot.scale == 1.0
    assert shot.origin == (0, 0)
    assert shot.image.size == (2560, 1440)


@pytest.mark.parametrize(
    ("scale", "expected_origin", "expected_size"),
    [
        (1.0, (-1920, 161), (1920, 1080)),
        (2.0, (-3840, 322), (3840, 2160)),
        (1.5, (-2880, 242), (2880, 1620)),
    ],
)
def test_capture_negative_origin_monitor_left_of_primary(
    scale: float,
    expected_origin: tuple[int, int],
    expected_size: tuple[int, int],
) -> None:
    monitors = [
        {"left": -1920, "top": 0, "width": 4480, "height": 1440},
        {"left": 0, "top": 0, "width": 2560, "height": 1440},
        {"left": -1920, "top": 161, "width": 1920, "height": 1080},
    ]
    backend = FakeMSS(monitors=monitors, scale=scale)

    shot = MSSScreen(backend=backend, cursor=lambda: (-960, 701)).capture()

    assert shot.monitor == 2
    assert shot.scale == scale
    assert shot.origin == expected_origin
    assert shot.image.size == expected_size
    assert backend.grabbed == monitors[2]

    center = point_from('{"x": 500, "y": 500}', shot, (1280, 720))
    assert center.found
    assert (center.x, center.y) == (-960, 701)

    cropped = close_up(shot, (-1600, 261, 800, 600))
    assert cropped is not None
    crop_center = point_from('{"x": 500, "y": 500}', cropped, (800, 600))
    assert (crop_center.x, crop_center.y) == (-1200, 561)


def test_negative_origin_cursor_boundaries_and_fallback() -> None:
    monitors = [
        {"left": -1920, "top": 0, "width": 4480, "height": 1440},
        {"left": 0, "top": 0, "width": 2560, "height": 1440},
        {"left": -1920, "top": 161, "width": 1920, "height": 1080},
    ]
    backend = FakeMSS(monitors=monitors, scale=1.0)

    # Left-top edge of the left monitor is inclusive; x == 0 belongs to the primary monitor.
    assert MSSScreen(backend=backend, cursor=lambda: (-1920, 161)).capture().monitor == 2
    assert MSSScreen(backend=backend, cursor=lambda: (-1, 1240)).capture().monitor == 2
    assert MSSScreen(backend=backend, cursor=lambda: (0, 161)).capture().monitor == 1
    # Cursor in a vertical dead zone above the shorter left monitor falls back to monitor 1.
    assert MSSScreen(backend=backend, cursor=lambda: (-500, 50)).capture().monitor == 1

    # A cursor read failure (for example on a secure desktop) also falls back to monitor 1.
    def broken_cursor() -> tuple[int, int]:
        raise OSError("cursor unavailable")

    assert MSSScreen(backend=backend, cursor=broken_cursor).capture().monitor == 1


@pytest.mark.parametrize(
    ("scale", "expected_origin", "expected_size"),
    [
        (1.0, (2560, -240), (1080, 1920)),
        (2.0, (5120, -480), (2160, 3840)),
    ],
)
def test_capture_rotated_portrait_monitor_metadata(
    scale: float,
    expected_origin: tuple[int, int],
    expected_size: tuple[int, int],
) -> None:
    monitors = [
        {"left": 0, "top": -240, "width": 3640, "height": 1920},
        {"left": 0, "top": 0, "width": 2560, "height": 1440},
        {"left": 2560, "top": -240, "width": 1080, "height": 1920},
    ]
    backend = FakeMSS(monitors=monitors, scale=scale)

    shot = MSSScreen(backend=backend, cursor=lambda: (3100, 720)).capture()

    assert shot.monitor == 2
    assert shot.scale == scale
    assert shot.origin == expected_origin
    assert shot.image.size == expected_size

    resized, factor = downscale(shot.image, max_side=1280)
    assert resized.size == (720, 1280)
    assert factor == pytest.approx(1280 / expected_size[1])

    center = point_from('{"x": 500, "y": 500}', shot, resized.size)
    assert center.found
    assert (center.x, center.y) == (3100, 720)


def test_capture_raises_when_no_monitor_is_available() -> None:
    backend = FakeMSS(monitors=[{"left": 0, "top": 0, "width": 0, "height": 0}], scale=1.0)
    with pytest.raises(RuntimeError, match="No monitor"):
        MSSScreen(backend=backend, cursor=lambda: (0, 0)).capture()


def test_default_capture_opens_and_closes_fresh_mss_per_thread(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import threading

    opened: list[int] = []
    closed: list[int] = []

    class ThreadBoundMSS(FakeMSS):
        def __init__(self) -> None:
            super().__init__(scale=1.0)
            self.owner = threading.get_ident()
            opened.append(self.owner)

        def __enter__(self) -> "ThreadBoundMSS":
            return self

        def __exit__(self, *args: object) -> None:
            closed.append(self.owner)

        def grab(self, area: dict[str, int]) -> FakeCapture:
            if threading.get_ident() != self.owner:
                raise RuntimeError("Windows graphics function failed: BitBlt")
            return super().grab(area)

    monkeypatch.setattr(screen, "_open_mss", ThreadBoundMSS)
    screen_client = MSSScreen(cursor=lambda: (100, 100))

    results: list[int] = []
    for _ in range(2):
        worker = threading.Thread(target=lambda: results.append(screen_client.capture().monitor))
        worker.start()
        worker.join()

    assert results == [1, 1]
    assert len(opened) == 2
    assert closed == opened
    assert screen_client._backend is None


def test_injected_backend_is_reused_without_closing() -> None:
    closed = False

    class CountingMSS(FakeMSS):
        def __exit__(self, *args: object) -> None:
            nonlocal closed
            closed = True

    backend = CountingMSS(scale=1.0)
    screen_client = MSSScreen(backend=backend, cursor=lambda: (100, 100))
    assert screen_client.capture().monitor == 1
    assert screen_client.capture().monitor == 1
    assert not closed


def test_pinned_monitor_applies_to_fresh_mss_sessions(monkeypatch: pytest.MonkeyPatch) -> None:
    monitors = [
        {"left": -1920, "top": 0, "width": 4480, "height": 1440},
        {"left": 0, "top": 0, "width": 2560, "height": 1440},
        {"left": -1920, "top": 161, "width": 1920, "height": 1080},
    ]

    class SessionMSS(FakeMSS):
        def __init__(self) -> None:
            super().__init__(monitors=monitors, scale=1.0)

        def __enter__(self) -> "SessionMSS":
            return self

        def __exit__(self, *args: object) -> None:
            pass

    monkeypatch.setattr(screen, "_open_mss", SessionMSS)
    shot = MSSScreen(cursor=lambda: (1280, 720), monitor=2).capture()
    assert shot.monitor == 2
    assert shot.origin == (-1920, 161)


def test_pinned_monitor_ignores_cursor_and_stays_locked_in_finder() -> None:
    from localdive.agent.finder import Finder
    from localdive.api import Runtime
    from localdive.config import profile_config
    from localdive.events import EventBus
    from localdive.interfaces import Point
    from localdive.perception.windows import NoWindows
    from localdive.safety.killswitch import KillSwitch

    monitors = [
        {"left": -1920, "top": 0, "width": 4480, "height": 1440},
        {"left": 0, "top": 0, "width": 2560, "height": 1440},
        {"left": -1920, "top": 161, "width": 1920, "height": 1080},
    ]
    backend = FakeMSS(monitors=monitors, scale=1.0)
    # Cursor is on monitor 1 (1280, 720), but screen is pinned to monitor 2.
    screen = MSSScreen(backend=backend, cursor=lambda: (1280, 720), monitor=2)
    shot = screen.capture()
    assert shot.monitor == 2
    assert shot.origin == (-1920, 161)

    with pytest.raises(ValueError, match=">= 1"):
        MSSScreen(backend=backend, monitor=0)

    class StubElements:
        def snapshot(self, *args: object, **kwargs: object) -> object:
            raise AssertionError("not called")

    class StubEyes:
        def locate(self, *args: object, **kwargs: object) -> Point:
            return Point(0, 0, found=False)

    finder = Finder(
        screen,
        StubElements(),  # type: ignore[arg-type]
        NoWindows("none"),
        StubEyes(),  # type: ignore[arg-type]
        stop=KillSwitch(),
        bus=EventBus(),
        clear_ring=lambda: None,
    )
    # Aiming at a coordinate on monitor 1 must remain strictly on pinned monitor 2.
    aimed = finder._aim((1280, 720))
    assert aimed.monitor == 2
    assert finder.capture().monitor == 2

    cfg = profile_config("tiny")
    assert cfg["monitor"] == 0
    cfg["monitor"] = 2
    rt = Runtime(cfg)
    assert isinstance(rt.screen, MSSScreen)
    assert rt.screen.pinned_monitor == 2
