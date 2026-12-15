import math

import pytest
from PySide6.QtGui import QColor

from localdive.overlay import theme
from localdive.overlay.pill import css, rule
from localdive.overlay.theme import Palette, Status, classify_status


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Listening", Status.LISTENING),
        ("Thinking", Status.THINKING),
        ("Clicking Send", Status.ACTING),
        ("Typing hello", Status.ACTING),
        ("Speaking", Status.SPEAKING),
        ("Done", Status.DONE),
        ("Ready", Status.DONE),
        ("Stopped", Status.DONE),
        ("Error: no screen", Status.ERROR),
        ("Permission denied", Status.ERROR),
        ("", Status.IDLE),
        ("   ", Status.IDLE),
    ],
)
def test_classify_status(text: str, expected: Status) -> None:
    assert classify_status(text) is expected


def test_every_status_has_its_own_colour() -> None:
    palette = Palette()
    colours = [palette.for_status(status).name() for status in Status if status is not Status.IDLE]
    assert len(set(colours)) == len(colours) - 1  # done shares the green with listening


def _luminance(rgb: tuple[int, int, int]) -> float:
    def channel(value: float) -> float:
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(value) for value in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def _over(color: QColor, base: tuple[int, int, int]) -> tuple[int, int, int]:
    alpha = color.alpha() / 255
    return tuple(
        round(c * alpha + b * (1 - alpha))
        for c, b in zip((color.red(), color.green(), color.blue()), base, strict=False)
    )


@pytest.mark.parametrize("base", [(255, 255, 255), (128, 128, 128), (0, 0, 0)])
def test_text_keeps_wcag_aa_contrast_over_any_background(base: tuple[int, int, int]) -> None:
    palette = Palette()
    glass = _over(palette.bg, base)
    assert _contrast((palette.text.red(), palette.text.green(), palette.text.blue()), glass) >= 7
    assert (
        _contrast(
            (palette.text_dim.red(), palette.text_dim.green(), palette.text_dim.blue()), glass
        )
        >= 4.5
    )
    button = (palette.accent.red(), palette.accent.green(), palette.accent.blue())
    assert _contrast((11, 18, 32), button) >= 4.5
    assert (
        _contrast((255, 255, 255), (palette.stop.red(), palette.stop.green(), palette.stop.blue()))
        >= 4.5
    )


def test_reduced_motion_shortens_transitions_to_zero() -> None:
    theme.set_reduced_motion(True)
    assert theme.reduced_motion() is True
    assert theme.motion_duration() == 0
    theme.set_reduced_motion(False)
    assert theme.reduced_motion() is False
    assert theme.motion_duration() == theme.TRANSITION_MS
    theme.set_reduced_motion(None)
    assert theme.motion_duration() in (0, theme.TRANSITION_MS)


def test_os_detection_is_cached(qapp, monkeypatch: pytest.MonkeyPatch) -> None:
    theme._os_reduced = None
    calls = []
    monkeypatch.setattr(theme, "_os_prefers_reduced_motion", lambda: calls.append(1) or True)
    assert theme.reduced_motion() is True
    assert theme.reduced_motion() is True
    assert calls == [1]
    theme._os_reduced = None
    theme.set_reduced_motion(None)


def test_font_is_the_system_ui_font_at_a_pixel_size(qapp) -> None:
    font = theme.font(12)
    assert font.pixelSize() == 12
    assert font.families()[0] == theme._font_stack()[0]
    assert "DejaVu Sans" in font.families() or "Segoe UI" in font.families()
    assert theme.font(12) is font
    assert theme.font(13).pixelSize() == 13


def test_rgba_changes_only_the_alpha() -> None:
    base = QColor(10, 20, 30, 200)
    out = theme.rgba(base, 40)
    assert (out.red(), out.green(), out.blue(), out.alpha()) == (10, 20, 30, 40)
    assert base.alpha() == 200


def test_style_sheet_helpers() -> None:
    assert css(QColor(1, 2, 3, 4)) == "rgba(1,2,3,4)"
    assert (
        rule("QPushButton", "color: red", "border: none")
        == "QPushButton { color: red; border: none; }"
    )


def test_glass_and_shadow_paint(qapp) -> None:
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QImage, QPainter

    image = QImage(120, 80, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    theme.draw_shadow(painter, QRect(30, 20, 60, 40), 8)
    theme.draw_glass(
        painter, QRect(30, 20, 60, 40), 8, QColor(18, 20, 26, 216), QColor(255, 255, 255, 30)
    )
    painter.end()
    assert image.pixelColor(60, 40).alpha() > 200
    assert image.pixelColor(2, 2).alpha() == 0
    assert 0 < image.pixelColor(24, 40).alpha() < 60  # the shadow fades out
    assert math.isfinite(image.pixelColor(30, 20).alpha())
