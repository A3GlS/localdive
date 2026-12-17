from __future__ import annotations

import logging
import socket
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from localdive import hotkeys
from localdive.hotkeys import GlobalHotkeys, Hotkey, HotkeyError, parse_hotkey


@pytest.mark.parametrize(
    ("text", "key", "modifiers"),
    [
        ("ctrl+alt+space", "space", {"ctrl", "alt"}),
        ("  Control + Option + Space ", "space", {"ctrl", "alt"}),
        ("win+shift+L", "l", {"cmd", "shift"}),
        ("command+Page Up", "page_up", {"cmd"}),
        ("ctrl+plus", "+", {"ctrl"}),
        ("ctrl+alt+ö", "ö", {"ctrl", "alt"}),
        ("escape", "esc", set()),
        ("f12", "f12", set()),
    ],
)
def test_shortcuts_are_written_in_many_ways(text: str, key: str, modifiers: set[str]) -> None:
    assert parse_hotkey(text) == Hotkey(text, key, frozenset(modifiers))


@pytest.mark.parametrize("text", ["", "+", "ctrl", "ctrl+alt", "a+b", "ctrl+nokey+x", "ctrl+foo"])
def test_what_is_no_shortcut_is_explained(text: str) -> None:
    with pytest.raises(HotkeyError, match="ctrl\\+alt\\+space") as info:
        parse_hotkey(text)
    assert (info.value.code, info.value.values) == ("hotkey_invalid", {"key": text})


class FakeSystem:
    """Stands in for one of the modules that talk to the system."""

    def __init__(self) -> None:
        self.refused: dict[str, HotkeyError] = {}
        self.registered: list[FakeRegistration] = []
        self.down: set[str] = set()

    def refuse(self, code: str, *texts: str) -> None:
        for text in texts:
            self.refused[text] = HotkeyError(code, key=text, character="ł")

    def Registration(self, hotkey: Hotkey, *callbacks: Any) -> FakeRegistration:  # noqa: N802
        if hotkey.text in self.refused:
            raise self.refused[hotkey.text]
        if hotkey in [other.hotkey for other in self.registered]:
            raise HotkeyError("hotkey_taken", key=hotkey.text)
        registration = FakeRegistration(self, hotkey, *callbacks)
        self.registered.append(registration)
        return registration

    def key_state(self, key: str) -> Callable[[], bool]:
        return lambda: key in self.down


@dataclass
class FakeRegistration:
    system: FakeSystem
    hotkey: Hotkey
    on_press: Callable[[], None]
    on_release: Callable[[], None] | None = None

    def close(self) -> None:
        self.system.registered.remove(self)


@pytest.fixture(autouse=True)
def folder(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Where localdive remembers what the user has read already."""
    monkeypatch.setattr(hotkeys, "user_data_dir", lambda name: str(tmp_path / name))
    return tmp_path


@pytest.fixture
def system(monkeypatch: pytest.MonkeyPatch) -> FakeSystem:
    system = FakeSystem()
    monkeypatch.setattr(hotkeys, "_system", lambda: system)
    return system


def run_once(**options: Any) -> tuple[list[HotkeyError], dict[str, str]]:
    """Start and stop. Returns what the user reads and the shortcuts that worked."""
    keys = GlobalHotkeys(**{"on_ptt_press": print, "on_textbox": print, **options})
    problems, active = keys.start(), dict(keys.active)
    keys.stop()
    return problems, active


def test_the_shortcuts_run_their_callbacks(system: FakeSystem) -> None:
    log: list[str] = []
    keys = GlobalHotkeys(
        on_ptt_press=lambda: log.append("down"),
        on_ptt_release=lambda: log.append("up"),
        on_textbox=lambda: log.append("bar"),
    )
    assert keys.start() == []
    assert keys.active == {"push_to_talk": "ctrl+alt+space", "text_box": "ctrl+alt+l"}
    talk, bar = system.registered
    talk.on_press()
    talk.on_release()
    bar.on_press()
    assert bar.on_release is None
    assert log == ["down", "up", "bar"]
    keys.stop()
    keys.stop()
    assert system.registered == []
    assert keys.active == {}


@pytest.mark.parametrize("code", ["hotkey_taken", "hotkey_types", "hotkey_system"])
def test_a_default_that_is_not_free_moves_to_the_next_one(
    system: FakeSystem, caplog: pytest.LogCaptureFixture, code: str
) -> None:
    """Nobody ends up without a shortcut. The user reads the new one once."""
    system.refuse(code, "ctrl+alt+l", "ctrl+shift+space", "ctrl+alt+space")
    with caplog.at_level(logging.INFO):
        problems, active = run_once()
    assert active == {"push_to_talk": "ctrl+alt+shift+space", "text_box": "ctrl+alt+enter"}
    assert [(problem.code, problem.values) for problem in problems] == [
        ("hotkey_replaced", {"key": "ctrl+alt+space", "new": "ctrl+alt+shift+space"}),
        ("hotkey_replaced", {"key": "ctrl+alt+l", "new": "ctrl+alt+enter"}),
    ]
    assert str(system.refused["ctrl+alt+l"]) in caplog.text
    assert run_once() == ([], active)
    system.refuse(code, "ctrl+alt+enter")
    del system.refused["ctrl+shift+space"]
    problems, active = run_once()
    assert active["text_box"] == "ctrl+shift+space"
    assert [problem.values["new"] for problem in problems] == ["ctrl+shift+space"]


def test_a_default_without_a_free_alternative_names_the_first_reason(system: FakeSystem) -> None:
    system.refuse("hotkey_types", "ctrl+alt+l")
    system.refuse("hotkey_taken", "ctrl+shift+space", "ctrl+alt+enter")
    problems, active = run_once()
    assert [problem.code for problem in problems] == ["hotkey_types"]
    assert list(active) == ["push_to_talk"]


def test_a_shortcut_of_the_user_is_never_replaced(system: FakeSystem) -> None:
    """The message comes at every start, because only the user can solve it."""
    system.refuse("hotkey_taken", "ctrl+alt+k")
    for _ in range(2):
        problems, active = run_once(textbox="ctrl+alt+k", ptt="ctrl+alt")
        assert [(problem.code, problem.values["key"]) for problem in problems] == [
            ("hotkey_invalid", "ctrl+alt"),
            ("hotkey_taken", "ctrl+alt+k"),
        ]
        assert "config.toml" in str(problems[1])
        assert active == {}


def test_a_default_makes_room_for_a_shortcut_of_the_user(system: FakeSystem) -> None:
    problems, active = run_once(textbox="Control+Alt+Space")
    assert active == {"text_box": "Control+Alt+Space", "push_to_talk": "ctrl+alt+shift+space"}
    assert [problem.code for problem in problems] == ["hotkey_replaced"]


def test_an_empty_setting_switches_a_shortcut_off(system: FakeSystem) -> None:
    assert run_once(ptt="") == ([], {"text_box": "ctrl+alt+l"})


def test_a_wrong_stop_key_leaves_escape(system: FakeSystem) -> None:
    looked_at: list[str] = []
    system.key_state = lambda key: looked_at.append(key) or (lambda: False)  # type: ignore[method-assign]
    problems, active = run_once(stop="nokey", on_stop=print)
    assert [problem.code for problem in problems] == ["hotkey_invalid"]
    assert looked_at == ["esc"]
    assert active == {
        "push_to_talk": "ctrl+alt+space",
        "text_box": "ctrl+alt+l",
        "stop": "escape",
    }


def test_the_stop_key_is_named_as_it_was_set(system: FakeSystem) -> None:
    looked_at: list[str] = []
    system.key_state = lambda key: looked_at.append(key) or (lambda: False)  # type: ignore[method-assign]
    problems, active = run_once(stop="F9", on_stop=print)
    assert problems == []
    assert (looked_at, active["stop"]) == (["f9"], "F9")


def test_without_a_stop_callback_nothing_looks_at_the_keys(system: FakeSystem) -> None:
    system.key_state = lambda key: pytest.fail(f"looked at {key}")
    assert "stop" not in run_once()[1]


def test_the_stop_key_works_twice_in_a_row(
    system: FakeSystem, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = SimpleNamespace(value=100.0)
    monkeypatch.setattr(hotkeys, "time", SimpleNamespace(monotonic=lambda: now.value))
    stops: list[float] = []
    seen = threading.Semaphore(0)
    keys = GlobalHotkeys(stop="escape", double_tap=0.6, on_stop=lambda: stops.append(now.value))
    real = system.key_state("esc")
    monkeypatch.setattr(system, "key_state", lambda key: lambda: (seen.release(), real())[1])
    assert keys.start() == []

    def step(at: float, down: bool) -> None:
        now.value = at
        (system.down.add if down else system.down.discard)("esc")
        while seen.acquire(blocking=False):
            pass
        for _ in range(2):  # The first look may have started before the change.
            assert seen.acquire(timeout=2)

    for at, down in [(1, True), (1.1, False), (3, True), (3.1, False), (3.5, True)]:
        step(at, down)
    assert stops == [3.5]
    step(3.9, True)  # still held
    step(4.0, False)
    step(4.05, True)  # the third press starts a new pair
    assert stops == [3.5]
    keys.stop()


def test_wayland_is_explained(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(hotkeys.sys, "platform", "linux")
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    monkeypatch.setenv("DISPLAY", ":0")  # XWayland sees the keys of its own programs only
    (problem,), active = run_once()
    assert problem.code == "hotkeys_wayland"
    assert "localdive up" in str(problem)
    assert run_once() == ([], active) == ([], {})


def test_a_missing_display_is_explained(monkeypatch: pytest.MonkeyPatch) -> None:
    pytest.importorskip("Xlib")
    monkeypatch.setattr(socket, "AF_UNIX", 1, raising=False)
    monkeypatch.setattr(hotkeys.sys, "platform", "linux")
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    monkeypatch.setenv("DISPLAY", ":987")
    started = time.monotonic()
    (problem,), _ = run_once(on_stop=print)
    assert problem.code == "hotkeys_unavailable"
    assert ":987" in problem.values["reason"]
    assert time.monotonic() - started < 5
