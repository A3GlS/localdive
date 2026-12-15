import math

import pytest
from PySide6.QtGui import QColor

from localdive.overlay import theme
from localdive.overlay.theme import Palette, Status


def _luminance(rgb: tuple[int, int, int]) -> float:
    def channel(value: float) -> float:
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    red, green, blue = (channel(value) for value in rgb)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _contrast(a: QColor, b: QColor) -> float:
    first = _luminance((a.red(), a.green(), a.blue()))
    second = _luminance((b.red(), b.green(), b.blue()))
    high, low = sorted((first, second), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("dark", [False, True])
def test_palette_keeps_text_and_controls_at_wcag_aa(dark: bool) -> None:
    palette = Palette.for_mode("dark" if dark else "light")

    assert _contrast(palette.text, palette.panel_opaque) >= 7
    assert _contrast(palette.text_dim, palette.panel_opaque) >= 4.5
    assert _contrast(palette.control_text, palette.control_active) >= 4.5
    assert _contrast(palette.danger_text, palette.danger) >= 4.5


def test_light_and_dark_palettes_are_distinct() -> None:
    light = Palette.for_mode("light")
    dark = Palette.for_mode("dark")

    assert light.is_dark is False
    assert dark.is_dark is True
    assert light.panel.lightness() > dark.panel.lightness()
    assert light.text.lightness() < dark.text.lightness()


def test_every_operating_state_has_a_colour() -> None:
    palette = Palette.for_mode("dark")

    assert {palette.for_status(status).name() for status in Status} == {
        palette.idle.name(),
        palette.listening.name(),
        palette.thinking.name(),
        palette.acting.name(),
        palette.speaking.name(),
        palette.error.name(),
    }


def test_motion_uses_the_brief_duration_and_respects_reduction() -> None:
    theme.set_reduced_motion(False)
    assert 150 <= theme.motion_duration() <= 250
    theme.set_reduced_motion(True)
    assert theme.motion_duration() == 0
    theme.set_reduced_motion(None)


def test_geometry_tokens_match_the_overlay_brief() -> None:
    assert theme.PILL_RADIUS == 28
    assert theme.CARD_RADIUS <= theme.PILL_RADIUS
    assert math.isfinite(theme.PANEL_MARGIN)
