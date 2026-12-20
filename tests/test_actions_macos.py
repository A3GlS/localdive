"""The Quartz events of the macOS backend, built for real and recorded instead of sent."""

import sys
from types import SimpleNamespace
from typing import Any

import pytest

if sys.platform != "darwin":
    pytest.skip("macOS only", allow_module_level=True)

import Quartz

import localdive.actions.macos as macos
from localdive.actions.macos import MacBackend

COMMAND, SHIFT = Quartz.kCGEventFlagMaskCommand, Quartz.kCGEventFlagMaskShift
FN = Quartz.kCGEventFlagMaskSecondaryFn


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    events: list[Any] = []
    monkeypatch.setattr(Quartz, "CGPreflightPostEventAccess", lambda: True)
    monkeypatch.setattr(Quartz, "CGEventPost", lambda tap, event: events.append(event))
    monkeypatch.setattr(Quartz, "CGEventPostToPid", lambda pid, event: events.append(event))
    monkeypatch.setattr(macos, "_front_pid", lambda: 10)
    return events


def test_double_click_carries_the_click_count(sent: list[Any]) -> None:
    backend = MacBackend()
    backend.move_to(10, 20)
    for clicks in (1, 2):
        backend.mouse_down("left", clicks)
        backend.mouse_up("left", clicks)

    field = Quartz.kCGMouseEventClickState
    counts = [Quartz.CGEventGetIntegerValueField(event, field) for event in sent[1:]]
    assert counts == [1, 1, 2, 2]
    assert all(tuple(Quartz.CGEventGetLocation(event)) == (10, 20) for event in sent)


def test_moving_with_a_held_button_is_a_drag(sent: list[Any]) -> None:
    backend = MacBackend()
    backend.mouse_down("left")
    backend.move_to(5, 5)
    backend.mouse_up("left")
    backend.move_to(6, 6)

    assert [Quartz.CGEventGetType(event) for event in sent] == [
        Quartz.kCGEventLeftMouseDown,
        Quartz.kCGEventLeftMouseDragged,
        Quartz.kCGEventLeftMouseUp,
        Quartz.kCGEventMouseMoved,
    ]


def test_shortcut_carries_its_modifiers(sent: list[Any]) -> None:
    backend = MacBackend()
    backend.key_down("cmd")
    backend.key_down("c")
    backend.key_up("c")
    backend.key_up("cmd")

    flags = [Quartz.CGEventGetFlags(event) for event in sent]
    assert flags == [COMMAND, COMMAND, COMMAND, 0]


@pytest.mark.parametrize(
    "key, expected_code",
    [
        ("a", 12),
        ("q", 0),
    ],
)
def test_shortcut_uses_active_keyboard_layout(
    sent: list[Any],
    monkeypatch: pytest.MonkeyPatch,
    key: str,
    expected_code: int,
) -> None:
    layout = {
        "a": (12, 0),
        "q": (0, 0),
    }

    monkeypatch.setattr(MacBackend, "_layout", lambda self: layout)

    backend = MacBackend()
    backend.key_down("cmd")
    backend.key_down(key)
    backend.key_up(key)
    backend.key_up("cmd")

    field = Quartz.kCGKeyboardEventKeycode

    assert Quartz.CGEventGetIntegerValueField(sent[1], field) == expected_code
    assert Quartz.CGEventGetIntegerValueField(sent[2], field) == expected_code
    assert Quartz.CGEventGetFlags(sent[1]) == COMMAND


def test_shortcut_falls_back_to_us_layout(sent: list[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    layout = {"α": (0, 0), "ψ": (8, 0)}
    monkeypatch.setattr(MacBackend, "_layout", lambda self: layout)

    backend = MacBackend()
    backend.key_down("cmd")
    backend.key_down("c")
    backend.key_up("c")
    backend.key_up("cmd")

    field = Quartz.kCGKeyboardEventKeycode

    assert Quartz.CGEventGetIntegerValueField(sent[1], field) == 8
    assert Quartz.CGEventGetIntegerValueField(sent[2], field) == 8
    assert Quartz.CGEventGetFlags(sent[1]) == COMMAND


def test_shortcut_respects_dvorak_command_switch(
    sent: list[Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    def simulated_event(event: Any) -> SimpleNamespace:
        code = Quartz.CGEventGetIntegerValueField(event, Quartz.kCGKeyboardEventKeycode)
        flags = Quartz.CGEventGetFlags(event)
        expected_code = 8 if flags & COMMAND else 34
        character = "c" if code == expected_code else ""

        return SimpleNamespace(characters=lambda: character)

    monkeypatch.setattr(
        macos,
        "NSEvent",
        SimpleNamespace(eventWithCGEvent_=simulated_event),
    )
    monkeypatch.setattr(
        macos,
        "time",
        SimpleNamespace(monotonic=lambda: 0.0),
    )

    backend = MacBackend()
    assert backend._layout()["c"] == (34, 0)
    backend.key_down("cmd")
    assert backend._layout()["c"] == (8, 0)
    backend.key_down("c")
    backend.key_up("c")
    backend.key_up("cmd")

    field = Quartz.kCGKeyboardEventKeycode

    assert Quartz.CGEventGetIntegerValueField(sent[1], field) == 8
    assert Quartz.CGEventGetIntegerValueField(sent[2], field) == 8
    assert Quartz.CGEventGetFlags(sent[1]) == COMMAND
    assert backend._layout()["c"] == (34, 0)


def test_keyboard_event_is_posted_to_the_front_app(
    sent: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    targets: list[int] = []
    monkeypatch.setattr(Quartz, "CGEventPostToPid", lambda pid, event: targets.append(pid))
    monkeypatch.setattr(macos, "_front_pid", lambda: 42)

    MacBackend().key_down("a")

    assert targets == [42]


@pytest.mark.parametrize("key", ["f9", "down", "page_down", "home", "delete"])
def test_special_key_release_clears_the_system_fn_flag(sent: list[Any], key: str) -> None:
    backend = MacBackend()

    backend.key_down(key)
    backend.key_up(key)

    assert Quartz.CGEventGetFlags(sent[-1]) & FN == 0


def test_typed_text_is_the_character_itself(sent: list[Any]) -> None:
    backend = MacBackend()
    for character in ("A", "ğ", "👍"):
        backend.type_character(character)

    texts = [Quartz.CGEventKeyboardGetUnicodeString(event, 8, None, None)[1] for event in sent]
    assert texts == ["A", "A", "ğ", "ğ", "👍", "👍"]
    assert [Quartz.CGEventGetFlags(event) for event in sent] == [0] * 6


def test_key_that_the_layout_lacks_is_an_error(sent: list[Any]) -> None:
    with pytest.raises(ValueError, match="no key for"):
        MacBackend().key_down("字")
    assert sent == []


def test_missing_permission_says_where_to_allow_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Quartz, "CGPreflightPostEventAccess", lambda: False)
    monkeypatch.setattr(Quartz, "CGRequestPostEventAccess", lambda: False)
    with pytest.raises(PermissionError, match="Privacy & Security > Accessibility"):
        MacBackend()
