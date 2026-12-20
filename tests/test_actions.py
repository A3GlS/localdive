import os
import time
from pathlib import Path
from typing import Any

import pytest

from localdive.actions.apps import open_target
from localdive.actions.input import PynputActuator
from localdive.safety.killswitch import KillSwitch, StoppedError

KEYS = {"ctrl", "shift", "alt", "alt_gr", "cmd", "win", "enter", "tab", "esc", "page_down", "f4"}


class RecordingBackend:
    keys = KEYS

    def __init__(self) -> None:
        self.events: list[tuple[Any, ...]] = []
        self.on_move = None

    def position(self) -> tuple[int, int]:
        return (0, 0)

    def move_to(self, x: int, y: int) -> None:
        self.events.append(("move", x, y))
        if self.on_move is not None:
            self.on_move()

    def mouse_down(self, button: str, clicks: int = 1) -> None:
        self.events.append(("down", button, clicks))

    def mouse_up(self, button: str, clicks: int = 1) -> None:
        self.events.append(("up", button, clicks))

    def scroll_by(self, dx: int, dy: int) -> None:
        self.events.append(("scroll", dx, dy))

    def key_down(self, key: str) -> None:
        self.events.append(("key_down", key))

    def key_up(self, key: str) -> None:
        self.events.append(("key_up", key))

    def type_character(self, character: str) -> None:
        self.events.append(("text", character))


def make_actuator(backend: RecordingBackend, **options: Any) -> PynputActuator:
    return PynputActuator(backend, sleep=lambda seconds: None, **options)


def test_click_double_right_and_scroll() -> None:
    backend = RecordingBackend()
    actuator = make_actuator(backend)

    actuator.click(10, 20, double=True)
    actuator.right_click(30, 40)
    actuator.scroll("down", amount=3, x=50, y=60)

    assert backend.events == [
        ("move", 10, 20),
        ("down", "left", 1),
        ("up", "left", 1),
        ("down", "left", 2),
        ("up", "left", 2),
        ("move", 30, 40),
        ("down", "right", 1),
        ("up", "right", 1),
        ("move", 50, 60),
        ("scroll", 0, -1),
        ("scroll", 0, -1),
        ("scroll", 0, -1),
    ]


@pytest.mark.parametrize(
    ("direction", "expected"),
    [("up", (0, 3)), ("down", (0, -3)), ("left", (-3, 0)), ("right", (3, 0))],
)
def test_scroll_direction_deltas(direction: str, expected: tuple[int, int]) -> None:
    backend = RecordingBackend()
    unit = (expected[0] // 3, expected[1] // 3)
    PynputActuator(backend).scroll(direction, amount=3)
    assert backend.events == [("scroll", *unit)] * 3


def test_scroll_rejects_unknown_direction_without_scrolling() -> None:
    backend = RecordingBackend()
    with pytest.raises(ValueError, match="up, down, left or right"):
        PynputActuator(backend).scroll("diagonal")
    assert backend.events == []


def test_typing_sends_every_character_and_real_keys_for_line_breaks() -> None:
    backend = RecordingBackend()
    text = "Merhaba 🌍 ğ\u3000字\u200d"

    make_actuator(backend).type_text(text + "\r\n\tx\x07")

    assert backend.events == [
        *(("text", character) for character in text),
        ("key_down", "enter"),
        ("key_up", "enter"),
        ("key_down", "tab"),
        ("key_up", "tab"),
        ("text", "x"),
    ]


@pytest.mark.parametrize(
    ("keys", "linux", "mac"),
    [
        (["mod", "shift", "p"], ["ctrl", "shift", "p"], ["cmd", "shift", "p"]),
        (["cmd", "c"], ["ctrl", "c"], ["cmd", "c"]),
        (["⌘+c"], ["ctrl", "c"], ["cmd", "c"]),
        (["win"], ["win"], ["cmd"]),
        (["Super", "d"], ["win", "d"], ["cmd", "d"]),
        (["meta+d"], ["win", "d"], ["cmd", "d"]),
        (["Ctrl + Shift + T"], ["ctrl", "shift", "t"], ["ctrl", "shift", "t"]),
        (["ctrl-c"], ["ctrl", "c"], ["ctrl", "c"]),
        (["ctrl shift t"], ["ctrl", "shift", "t"], ["ctrl", "shift", "t"]),
        (["ctrl++"], ["ctrl", "+"], ["ctrl", "+"]),
        (["ctrl--"], ["ctrl", "-"], ["ctrl", "-"]),
        (["+"], ["+"], ["+"]),
        ([" "], [" "], [" "]),
        (["Page Down"], ["page_down"], ["page_down"]),
        (["page-down"], ["page_down"], ["page_down"]),
        (["PgDn"], ["page_down"], ["page_down"]),
        (["left alt", "F4"], ["alt", "f4"], ["alt", "f4"]),
        (["AltGr", "q"], ["alt_gr", "q"], ["alt", "q"]),
        (["Return"], ["enter"], ["enter"]),
        (["ESCAPE"], ["esc"], ["esc"]),
        (["Ş"], ["ş"], ["ş"]),
        (["İ"], ["İ"], ["İ"]),
    ],
)
def test_key_spellings(keys: list[str], linux: list[str], mac: list[str]) -> None:
    for platform, expected in (("linux", linux), ("win32", linux), ("darwin", mac)):
        backend = RecordingBackend()
        make_actuator(backend, platform=platform).press_keys(keys)
        assert backend.events == [
            *(("key_down", key) for key in expected),
            *(("key_up", key) for key in reversed(expected)),
        ]


@pytest.mark.parametrize("keys", [["ctrl", "warp"], ["ctrl+warp"], [""], ["ctrl+"]])
def test_unknown_key_presses_nothing_and_names_the_choices(keys: list[str]) -> None:
    backend = RecordingBackend()

    with pytest.raises(ValueError, match="no key named .* such as enter"):
        make_actuator(backend).press_keys(keys)

    assert backend.events == []


def test_drag_moves_in_steps_and_releases_once() -> None:
    backend = RecordingBackend()

    make_actuator(backend).drag((0, 0), (90, 30))

    assert backend.events[0:2] == [("move", 0, 0), ("down", "left", 1)]
    assert backend.events[-2:] == [("move", 90, 30), ("up", "left", 1)]
    assert len(backend.events) > 10
    assert backend.events.count(("up", "left", 1)) == 1


def test_cursor_speed_is_the_time_to_the_target() -> None:
    backend = RecordingBackend()
    slept: list[float] = []

    PynputActuator(backend, cursor_speed=0.2, sleep=slept.append).move(120, 60)

    assert len(backend.events) == 12
    assert backend.events[-1] == ("move", 120, 60)
    assert all(0 < seconds <= 0.2 for seconds in slept)

    backend.events.clear()
    make_actuator(backend).move(120, 60)
    assert backend.events == [("move", 120, 60)]


def test_stop_ends_a_slow_move() -> None:
    stop = KillSwitch()
    backend = RecordingBackend()
    backend.on_move = stop.stop

    with pytest.raises(StoppedError):
        make_actuator(backend, stop=stop, cursor_speed=1.0).click(100, 100)

    assert len(backend.events) == 1


def test_stop_is_checked_before_each_input_event() -> None:
    stop = KillSwitch()
    backend = RecordingBackend()
    backend.on_move = stop.stop

    with pytest.raises(StoppedError):
        make_actuator(backend, stop=stop).click(10, 20)

    assert backend.events == [("move", 10, 20)]


def test_stop_releases_a_held_button() -> None:
    stop = KillSwitch()
    backend = RecordingBackend()
    actuator = PynputActuator(backend, stop=stop, sleep=lambda seconds: stop.stop())

    with pytest.raises(StoppedError):
        actuator.click(10, 20)

    assert backend.events == [("move", 10, 20), ("down", "left", 1), ("up", "left", 1)]


def test_error_in_a_shortcut_releases_every_key() -> None:
    class Broken(RecordingBackend):
        def key_down(self, key: str) -> None:
            super().key_down(key)
            if key == "t":
                raise OSError("the keyboard is gone")

    backend = Broken()
    with pytest.raises(OSError, match="keyboard is gone"):
        make_actuator(backend).press_keys(["ctrl", "shift", "t"])

    assert backend.events[-3:] == [("key_up", "t"), ("key_up", "shift"), ("key_up", "ctrl")]


def test_exit_in_the_middle_releases_what_is_held() -> None:
    backend = RecordingBackend()
    actuator = make_actuator(backend)
    with actuator._holding(backend.mouse_down, backend.mouse_up, "left"):
        actuator._release()
        assert backend.events[-1] == ("up", "left", 1)


def test_a_pause_never_waits_with_a_button_or_key_down() -> None:
    """The real mouse would drag and type with it if the pause came between press and release."""
    backend = RecordingBackend()

    class Pause(KillSwitch):
        def check(self) -> None:
            held = [event[0] for event in backend.events]
            assert held.count("down") == held.count("up")
            assert held.count("key_down") == held.count("key_up")

    actuator = make_actuator(backend, stop=Pause())
    actuator.click(1, 2, double=True)
    actuator.drag((0, 0), (50, 50))
    actuator.press_keys(["ctrl", "shift", "t"])


def test_own_input_can_be_told_from_the_user() -> None:
    backend = RecordingBackend()
    actuator = make_actuator(backend)
    assert actuator.pointer is None

    before = time.monotonic()
    actuator.move(5, 6)
    assert actuator.pointer == (5, 6)
    assert actuator.last_input >= before

    moved = actuator.last_input
    actuator.press_keys(["esc"])
    assert actuator.last_input >= moved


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


def test_open_target_macos_unknown_app_raises() -> None:
    def fake_launcher(command: list[str]) -> int | None:
        # `open -a` exits 1 when macOS cannot find the app.
        return 1 if command[-1] == "Unknown App" else None

    with pytest.raises(FileNotFoundError):
        open_target("Unknown App", platform="darwin", launcher=fake_launcher)


def test_open_target_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[str] = []
    monkeypatch.setattr(os, "startfile", opened.append, raising=False)

    open_target("example", platform="win32")

    assert opened == ["example"]
