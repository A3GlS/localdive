import base64
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from io import BytesIO
from typing import Any

import mss
from PIL import Image

from localdive.interfaces import Shot
from localdive.perception.windows import make_windows


@dataclass(frozen=True)
class WindowInfo:
    title: str = ""
    app: str = ""


def enable_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    import ctypes

    with suppress(AttributeError, OSError):
        ctypes.windll.shcore.SetProcessDpiAwareness(2)


def _cursor_position() -> tuple[int, int]:
    if sys.platform == "darwin":
        import Quartz

        place = Quartz.CGEventGetLocation(Quartz.CGEventCreate(None))
        return round(place.x), round(place.y)
    from pynput.mouse import Controller

    x, y = Controller().position
    return round(x), round(y)


def downscale(image: Image.Image, max_side: int = 1280) -> tuple[Image.Image, float]:
    if max_side < 1:
        raise ValueError("max_side must be positive")
    largest = max(image.size)
    factor = min(1.0, max_side / largest)
    if factor == 1.0:
        return image.copy(), factor
    size = tuple(max(1, round(side * factor)) for side in image.size)
    return image.resize(size, Image.Resampling.LANCZOS), factor


def png_bytes(image: Image.Image) -> bytes:
    buffer = BytesIO()
    image.save(buffer, format="PNG", compress_level=1)
    return buffer.getvalue()


def png_base64(image: Image.Image) -> str:
    return base64.b64encode(png_bytes(image)).decode("ascii")


def _open_mss() -> Any:
    factory = getattr(mss, "MSS", None) or mss.mss
    return factory()


class MSSScreen:
    def __init__(
        self,
        backend: Any | None = None,
        cursor: Callable[[], tuple[int, int]] | None = None,
        monitor: int | None = None,
    ) -> None:
        if monitor is not None and monitor < 1:
            raise ValueError("Monitor must be >= 1")
        enable_dpi_awareness()
        self._backend = backend
        self._cursor = cursor or _cursor_position
        self.pinned_monitor: int | None = monitor

    @property
    def backend(self) -> Any:
        if self._backend is None:
            self._backend = _open_mss()
        return self._backend

    @contextmanager
    def _session(self) -> Iterator[Any]:
        if self._backend is not None:
            yield self._backend
            return
        with _open_mss() as backend:
            yield backend

    def capture(self, monitor: int | None = None) -> Shot:
        with self._session() as backend:
            monitors = backend.monitors
            if len(monitors) < 2:
                raise RuntimeError("No monitor is available for capture")
            if monitor is not None:
                selected = monitor
            elif self.pinned_monitor is not None:
                selected = self.pinned_monitor
            else:
                selected = self._monitor_under_cursor(monitors)
            if selected < 1 or selected >= len(monitors):
                raise ValueError(f"Monitor must be between 1 and {len(monitors) - 1}")
            area = monitors[selected]
            captured = backend.grab(area)
        image = Image.frombytes(
            "RGB",
            (captured.width, captured.height),
            captured.rgb,
        )
        scale = captured.width / area["width"]
        origin = (round(area["left"] * scale), round(area["top"] * scale))
        return Shot(image=image, monitor=selected, origin=origin, scale=scale)

    def _monitor_under_cursor(self, monitors: list[dict[str, int]]) -> int:
        try:
            x, y = self._cursor()
        except Exception:
            return 1
        for index, area in enumerate(monitors[1:], start=1):
            if (
                area["left"] <= x < area["left"] + area["width"]
                and area["top"] <= y < area["top"] + area["height"]
            ):
                return index
        return 1


def active_window() -> WindowInfo:
    """Return the window to work in: the front one that is neither localdive nor its terminal."""
    try:
        window = make_windows().target()
    except Exception:
        window = None
    return WindowInfo() if window is None else WindowInfo(title=window.title, app=window.app)


enable_dpi_awareness()
