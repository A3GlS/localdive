"""Checks of a real desktop that need no model: windows, accessibility, input and the overlay.

They move the mouse and type, so they only run when LOCALDIVE_DESKTOP=1.
"""

import os
import sys
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from worlds import PracticeWindow, end, wait_for

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(os.environ.get("LOCALDIVE_DESKTOP") != "1", reason="needs a real desktop"),
]
Opener = Callable[..., PracticeWindow]


@pytest.fixture
def practice(tmp_path: Path) -> Iterator[Opener]:
    """Open practice windows and close them at the end."""
    opened: list[PracticeWindow] = []

    def opener(*options: str) -> PracticeWindow:
        window = PracticeWindow(f"window-{len(opened)}", tmp_path)
        opened.append(window)
        window.open(*options)
        wait_for(lambda: window.read()["active"], 10, "the practice app is not in front")
        time.sleep(0.5)
        return window

    yield opener
    for window in opened:
        end(window.process)


def reaches(window: PracticeWindow, key: str, value: Any, seconds: float = 3) -> None:
    """Wait until the app's own state has the value."""
    deadline = time.monotonic() + seconds
    while window.read()[key] != value and time.monotonic() < deadline:
        time.sleep(0.05)
    assert window.read()[key] == value


def inside(point: tuple[float, float], box: list[int]) -> bool:
    return box[0] <= point[0] <= box[0] + box[2] and box[1] <= point[1] <= box[1] + box[3]


def center(box: list[int]) -> tuple[int, int]:
    return box[0] + box[2] // 2, box[1] + box[3] // 2


def actuator() -> Any:
    from localdive.actions.input import PynputActuator

    return PynputActuator()


def test_front_window_is_the_target(practice: Opener) -> None:
    from localdive.perception.windows import make_windows

    practice("--title", "Other App", "--at", "60,60")
    front = practice("--screen", "appearance")
    windows = make_windows()
    target = windows.target()
    assert target is not None
    assert target.title == "Practice App"
    assert not target.own
    assert inside(center(front.read()["window"]), list(target.box))
    titles = [window.title for window in windows.windows()]
    assert titles.index("Practice App") < titles.index("Other App")


def test_window_can_be_brought_to_the_front(practice: Opener) -> None:
    from localdive.perception.windows import make_windows

    behind = practice("--title", "Other App", "--at", "60,60")
    practice()
    windows = make_windows()
    other = next(window for window in windows.windows() if window.title == "Other App")
    assert windows.activate(other)
    reaches(behind, "active", True)


def test_accessibility_sees_every_control(practice: Opener) -> None:
    from localdive.a11y import make_source

    window = practice("--screen", "appearance", "--set", "dark=true")
    snapshot = make_source().snapshot()
    assert snapshot.source != "none", snapshot.note
    boxes = window.read()["boxes"]
    found = {element.name: element for element in snapshot.elements}
    for name in ("Dark mode", "Compact layout", "Volume", "Blue accent", "Green accent", "Back"):
        assert name in found, f"{name} is missing in {sorted(found)}"
        assert inside(found[name].center, boxes[name]), f"{name}: {found[name].box} {boxes[name]}"
    assert found["Dark mode"].checked is True
    assert found["Compact layout"].checked is False


def test_click_lands_on_the_button(practice: Opener) -> None:
    window = practice("--screen", "appearance")
    actuator().click(*center(window.read()["boxes"]["Back"]))
    reaches(window, "events", ["open:settings"])
    assert window.read()["presses"] == 1


@pytest.mark.parametrize("text", ["buy milk", "süt al, ğüşıöç İĞÜŞÖÇ", "Größe: 5 € @home {a}"])
def test_typed_text_arrives_unchanged(practice: Opener, text: str) -> None:
    window = practice("--screen", "todo")
    actuator().click(*center(window.read()["boxes"]["New todo"]))
    actuator().type_text(text)
    reaches(window, "entry", text, 5)


def test_shortcut_reaches_the_app(practice: Opener) -> None:
    window = practice()
    actuator().press_keys(["mod", "n"])
    reaches(window, "events", ["new_note"])


def test_overlay_lets_clicks_through(practice: Opener) -> None:
    from PySide6.QtWidgets import QApplication

    from localdive.overlay.pointer import PointerOverlay

    window = practice("--screen", "appearance")
    box = window.read()["boxes"]["Back"]
    app = QApplication.instance() or QApplication([])
    pointer = PointerOverlay()
    pointer.sync_screens()

    def show(seconds: float) -> None:
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            app.processEvents()
            time.sleep(0.01)

    try:
        pointer.show_point(*center(box), "Click")
        pointer.show_box(tuple(box), "Click")
        show(1)
        actuator().click(*center(box))
        show(1)
        reaches(window, "events", ["open:settings"])
        assert window.read()["presses"] == 1
    finally:
        pointer.clear()
        pointer.hide()
        show(0.2)


def test_change_is_noticed(practice: Opener) -> None:
    from localdive.perception.change import difference, wait_until_still
    from localdive.perception.screen import MSSScreen

    window = practice("--screen", "appearance")
    screen = MSSScreen()
    before = wait_until_still(screen.capture)
    assert difference(before, screen.capture()) < 0.001
    actuator().click(*center(window.read()["boxes"]["Back"]))
    after = wait_until_still(screen.capture)
    assert difference(before, after, tuple(window.read()["window"])) > 0.005


@pytest.mark.skipif(sys.platform == "darwin", reason="macOS uses points everywhere")
def test_mouse_and_window_use_the_same_units(practice: Opener) -> None:
    window = practice("--screen", "canvas")
    actuator().click(*center(window.read()["boxes"]["Launch"]))
    reaches(window, "launched", 1)
