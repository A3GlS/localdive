"""Render overlay states to PNG files for review."""

import os
from pathlib import Path

import pytest
from PySide6.QtCore import QPointF, QRect

from localdive.overlay import theme
from localdive.overlay.pill import Pill
from localdive.overlay.pointer import PointerLayer

BUTTON = (640, 60, 740, 100)
STATES = (
    ("ready", "Ready", ""),
    ("listening", "Listening", "open the settings"),
    ("thinking", "Thinking", "open the settings"),
    ("acting", "Clicking Send", "open the settings"),
    ("speaking", "Speaking", "The Send button is at the top right."),
    ("done", "Done", "Message sent."),
    ("error", "Error: no screen", ""),
)


class FakeScreen:
    def __init__(self, name: str = "screen", rect: QRect | None = None) -> None:
        self._name = name
        self._rect = QRect(rect or QRect(0, 0, 800, 240))

    def name(self) -> str:
        return self._name

    def geometry(self) -> QRect:
        return QRect(self._rect)


def _save(widget, name: str, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    assert widget.grab().save(str(path), "PNG")
    return path


@pytest.fixture
def shots_dir(tmp_path: Path) -> Path:
    configured = os.environ.get("LOCALDIVE_SHOTS_DIR")
    return Path(configured) if configured else tmp_path


@pytest.fixture
def reduced() -> None:
    theme.set_reduced_motion(True)
    yield
    theme.set_reduced_motion(None)


def test_pill_states_render_to_png(qapp, backdrop, reduced, shots_dir: Path) -> None:
    pill = Pill(backdrop, window=False)
    pill.move(64, 150)
    pill.show()

    written = []
    for name, status, transcript in STATES:
        pill.set_status(status)
        pill.set_transcript(transcript)
        written.append(_save(backdrop, f"pill-{name}.png", shots_dir))

    assert len(written) == len(STATES)
    assert all(path.stat().st_size > 0 for path in written)


def test_pointer_ring_and_box_render_to_png(qapp, backdrop, reduced, shots_dir: Path) -> None:
    layer = PointerLayer(FakeScreen(), parent=backdrop)
    layer.show_box(BUTTON, "Send")
    layer.show_point(690, 80, "Send")
    layer.show()

    path = _save(backdrop, "pointer-ring-box.png", shots_dir)
    assert path.stat().st_size > 0


def test_pointer_ghost_glide_renders_to_png(qapp, backdrop, reduced, shots_dir: Path) -> None:
    layer = PointerLayer(FakeScreen(), parent=backdrop)
    layer.show_box(BUTTON, "Send")
    layer.show_point(690, 80, "Send")
    # The ghost mid-glide. Fixed values keep the committed PNG stable across runs.
    layer._ghost = QPointF(600, 120)
    layer._ghost_alpha = 0.85
    layer.show()

    path = _save(backdrop, "pointer-glide.png", shots_dir)
    assert path.stat().st_size > 0
