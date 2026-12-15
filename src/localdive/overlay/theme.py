"""Colours, radii, fonts and sizes for the overlay, in one place."""

from __future__ import annotations

import functools
import re
import sys
from dataclasses import dataclass, field
from enum import Enum

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter, QPalette, QPen

TRANSITION_MS = 160
PULSE_MS = 1400

PILL_HEIGHT = 44
PILL_RADIUS = 16
CONTROL_RADIUS = 9
CARD_RADIUS = 14
LABEL_RADIUS = 8
DOT_SIZE = 8
FONT_PX = 13
FONT_SMALL_PX = 11
FONT_WEIGHT = QFont.Weight.Medium
SHADOW_PASSES = 4

RING_RADIUS = 18
GHOST_FADE_MS = 500
GHOST_LINGER_MS = 600


class Status(str, Enum):
    IDLE = "idle"
    LISTENING = "listening"
    THINKING = "thinking"
    ACTING = "acting"
    SPEAKING = "speaking"
    DONE = "done"
    ERROR = "error"


_STATUS_WORDS: dict[Status, frozenset[str]] = {
    Status.LISTENING: frozenset({"listening"}),
    Status.THINKING: frozenset(
        {"thinking", "transcribing", "looking", "working", "downloading", "starting"}
    ),
    Status.SPEAKING: frozenset({"speaking", "saying"}),
    Status.DONE: frozenset(
        {"done", "complete", "completed", "finished", "ready", "idle", "stopped", "stopping"}
    ),
    Status.ERROR: frozenset(
        {"error", "failed", "failure", "fail", "denied", "refused", "blocked", "unavailable"}
    ),
}


def classify_status(text: str) -> Status:
    """Map a free status string onto a status kind. Unknown phrases count as acting."""
    words = set(re.findall(r"[a-z]+", text.lower()))
    for status in (Status.LISTENING, Status.THINKING, Status.SPEAKING, Status.ERROR, Status.DONE):
        if words & _STATUS_WORDS[status]:
            return status
    return Status.ACTING if words else Status.IDLE


@dataclass(frozen=True)
class Palette:
    bg: QColor = field(default_factory=lambda: QColor(18, 20, 26, 216))
    border: QColor = field(default_factory=lambda: QColor(255, 255, 255, 30))
    text: QColor = field(default_factory=lambda: QColor("#F2F4F7"))
    text_dim: QColor = field(default_factory=lambda: QColor("#A3ACBA"))
    field_bg: QColor = field(default_factory=lambda: QColor(255, 255, 255, 18))
    field_focus: QColor = field(default_factory=lambda: QColor(255, 255, 255, 30))
    segment_bg: QColor = field(default_factory=lambda: QColor(255, 255, 255, 20))
    segment_active: QColor = field(default_factory=lambda: QColor(255, 255, 255, 52))
    stop: QColor = field(default_factory=lambda: QColor("#B3261E"))
    stop_hover: QColor = field(default_factory=lambda: QColor("#D3402F"))
    accent: QColor = field(default_factory=lambda: QColor("#5B9CFF"))
    listening: QColor = field(default_factory=lambda: QColor("#3DDC97"))
    acting: QColor = field(default_factory=lambda: QColor("#FFB454"))
    speaking: QColor = field(default_factory=lambda: QColor("#B48CFF"))
    error: QColor = field(default_factory=lambda: QColor("#FF6B6B"))
    ring: QColor = field(default_factory=lambda: QColor("#FFD166"))
    callout_bg: QColor = field(default_factory=lambda: QColor(18, 20, 26, 232))

    def for_status(self, status: Status) -> QColor:
        return {
            Status.IDLE: self.text_dim,
            Status.LISTENING: self.listening,
            Status.THINKING: self.accent,
            Status.ACTING: self.acting,
            Status.SPEAKING: self.speaking,
            Status.DONE: self.listening,
            Status.ERROR: self.error,
        }[status]


def _font_stack() -> list[str]:
    system = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont).family()
    return [
        system,
        "Segoe UI",
        "SF Pro Text",
        "Helvetica Neue",
        "Cantarell",
        "Noto Sans",
        "Ubuntu",
        "Roboto",
        "DejaVu Sans",
        "Liberation Sans",
    ]


@functools.lru_cache(maxsize=1)
def font(pixel_size: int = FONT_PX, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    """The system UI font at a pixel size. Qt 6 scales pixel sizes with the display."""
    result = QFont()
    result.setFamilies(_font_stack())
    result.setPixelSize(pixel_size)
    result.setWeight(weight)
    return result


def rgba(color: QColor, alpha: int) -> QColor:
    """A copy of the colour with another alpha channel."""
    out = QColor(color)
    out.setAlpha(alpha)
    return out


# ---------------------------------------------------------------- motion

_reduced: bool | None = None
_os_reduced: bool | None = None


def set_reduced_motion(value: bool | None) -> None:
    """Override motion reduction. None asks the operating system."""
    global _reduced
    _reduced = value


def reduced_motion() -> bool:
    """True when animations should be skipped."""
    global _os_reduced
    if _reduced is not None:
        return _reduced
    if _os_reduced is None:
        _os_reduced = _os_prefers_reduced_motion()
    return _os_reduced


def motion_duration() -> int:
    """Length of a transition in milliseconds, 0 when motion is reduced."""
    return 0 if reduced_motion() else TRANSITION_MS


def _os_prefers_reduced_motion() -> bool:
    if sys.platform == "darwin":
        try:
            from AppKit import NSWorkspace

            return bool(NSWorkspace.sharedWorkspace().accessibilityDisplayShouldReduceMotion())
        except Exception:
            return False
    if sys.platform == "win32":
        try:
            import ctypes

            spi_get_client_area_animation = 0x1042
            enabled = ctypes.c_int(1)
            if not ctypes.windll.user32.SystemParametersInfoW(
                spi_get_client_area_animation, 0, ctypes.byref(enabled), 0
            ):
                return False
            return not enabled.value
        except Exception:
            return False
    return False


def draw_shadow(painter: QPainter, body: QRect, radius: int) -> None:
    """A soft shadow behind a rounded rectangle, painted in a few faint passes."""
    painter.setPen(Qt.PenStyle.NoPen)
    for step in range(1, SHADOW_PASSES + 1):
        painter.setBrush(QColor(0, 0, 0, 14 - step * 3))
        grow = step * 3
        painter.drawRoundedRect(
            body.adjusted(-grow, -grow + 8, grow, grow + 8),
            radius + grow,
            radius + grow,
        )


def draw_glass(painter: QPainter, body: QRect, radius: int, bg: QColor, border: QColor) -> None:
    painter.setBrush(bg)
    painter.setPen(QPen(border, 1.0))
    painter.drawRoundedRect(body.adjusted(0, 0, -1, -1), radius, radius)


def placeholder_color(widget, color: QColor) -> None:
    """Set a line edit's placeholder text colour."""
    palette = widget.palette()
    palette.setColor(QPalette.ColorRole.PlaceholderText, color)
    widget.setPalette(palette)
