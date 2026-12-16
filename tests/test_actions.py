import os
from pathlib import Path
from typing import Any

import pytest

from localdive.actions.apps import open_target
from localdive.actions.input import PynputActuator
from localdive.safety.killswitch import KillSwitch, StoppedError


class RecordingBackend:
    def __init__(self) -> None:
        self.events: list[tuple[Any, ...]] = []
        self.on_move = None

    def position(self) -> tuple[int, int]:
        return (0, 0)

    def move_to(self, x: int, y: int) -> None:
        self.events.append(("move", x, y))
        if self.on_move is not None:
            self.on_move()

    def mouse_down(self, button: str) -> None:
        self.events.append(("down", button))

    def mouse_up(self, button: str) -> None:
        self.events.append(("up", button))

    def scroll_by(self, dx: int, dy: int) -> None:
        self.events.append(("scroll", dx, dy))

    def key_down(self, key: str) -> None:
        self.events.append(("key_down", key))

    def key_up(self, key: str) -> None:
        self.events.append(("key_up", key))

    def type_character(self, character: str) -> None:
        self.events.append(("text", character))


def test_click_double_right_and_scroll() -> None:
    backend = RecordingBackend()
    actuator = PynputActuator(backend, sleep=lambda seconds: None)

    actuator.click(10, 20, double=True)
    actuator.right_click(30, 40)
    actuator.scroll("down", amount=3, x=50, y=60)

    assert backend.events == [
        ("move", 10, 20),
        ("down", "left"),
        ("up", "left"),
        ("down", "left"),
        ("up", "left"),
        ("move", 30, 40),
        ("down", "right"),
        ("up", "right"),
        ("move", 50, 60),
        ("scroll", 0, -3),
    ]


@pytest.mark.parametrize(
    ("direction", "expected"),
    [("up", (0, 3)), ("down", (0, -3)), ("left", (-3, 0)), ("right", (3, 0))],
)
def test_scroll_direction_deltas(direction: str, expected: tuple[int, int]) -> None:
    backend = RecordingBackend()
    PynputActuator(backend).scroll(direction, amount=3)
    assert backend.events == [("scroll", *expected)]


def test_scroll_rejects_unknown_direction_without_scrolling() -> None:
    backend = RecordingBackend()
    with pytest.raises(ValueError, match="up, down, left, or right"):
        PynputActuator(backend).scroll("diagonal")
    assert backend.events == []


def test_unicode_typing_and_cross_platform_modifiers() -> None:
    backend = RecordingBackend()
    actuator = PynputActuator(backend, platform="linux")

    actuator.type_text("Merhaba 🌍")
    actuator.press_keys(["mod", "shift", "p"])

    text = "Merhaba 🌍"
    assert backend.events[: len(text)] == [("text", character) for character in text]
    assert backend.events[-6:] == [
        ("key_down", "ctrl"),
        ("key_down", "shift"),
        ("key_down", "p"),
        ("key_up", "p"),
        ("key_up", "shift"),
        ("key_up", "ctrl"),
    ]

    mac_backend = RecordingBackend()
    PynputActuator(mac_backend, platform="darwin").press_keys(["mod", "q"])
    assert mac_backend.events[0] == ("key_down", "cmd")


def test_drag_uses_glide_and_releases_once() -> None:
    backend = RecordingBackend()
    actuator = PynputActuator(backend, sleep=lambda seconds: None)

    actuator.drag((0, 0), (2, 2))

    assert backend.events[0:2] == [("move", 0, 0), ("down", "left")]
    assert backend.events[-2:] == [("move", 2, 2), ("up", "left")]
    assert backend.events.count(("up", "left")) == 1


def test_stop_is_checked_before_each_input_event() -> None:
    stop = KillSwitch()
    backend = RecordingBackend()
    backend.on_move = stop.stop
    actuator = PynputActuator(backend, stop=stop)

    with pytest.raises(StoppedError):
        actuator.click(10, 20)

    assert backend.events == [("move", 10, 20)]


def test_open_target_per_os(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    commands: list[list[str]] = []
    local_file = tmp_path / "notes.txt"
    local_file.write_text("hello")

    open_target("https://example.com", platform="darwin", launcher=commands.append)
    open_target("Example App", platform="darwin", launcher=commands.append)
    open_target(str(local_file), platform="linux", launcher=commands.append)
    monkeypatch.setattr("localdive.actions.apps.shutil.which", lambda name: "/usr/bin/example")
    open_target("example", platform="linux", launcher=commands.append)

    assert commands == [
        ["open", "https://example.com"],
        ["open", "-a", "Example App"],
        ["xdg-open", str(local_file)],
        ["/usr/bin/example"],
    ]


def test_open_target_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[str] = []
    monkeypatch.setattr(os, "startfile", opened.append, raising=False)

    open_target("example", platform="win32")

    assert opened == ["example"]
