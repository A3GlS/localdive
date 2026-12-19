"""The keys of the keyboard on X11, recorded instead of sent to the X server."""

import enum
import sys
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest

if not sys.platform.startswith("linux"):
    pytest.skip("X11 only", allow_module_level=True)

from Xlib import X  # noqa: E402
from Xlib.protocol import event  # noqa: E402

from localdive.actions import input as input_module  # noqa: E402
from localdive.actions import x11
from localdive.actions.x11 import X11Keyboard

SHIFT, ALT_GR, A, Q, EIGHT = 50, 92, 38, 24, 17
DOWN, UP = X.KeyPress, X.KeyRelease


def key(*levels: int, second: tuple[int, ...] = ()) -> tuple[int, ...]:
    """Return a key as XKB has it: the four levels of the first group, then of the second."""
    return (*levels, *(0,) * (4 - len(levels)), *second, *(0,) * (4 - len(second)))


US = {
    50: key(0xFFE1),
    38: key(ord("a"), ord("A")),
    65: key(0x20),
    11: key(ord("2"), ord("@")),
}
GERMAN = {
    50: key(0xFFE1),
    92: key(0xFE03),
    38: key(ord("a"), ord("A"), 0xE4, 0xC4),
    24: key(ord("q"), ord("Q"), ord("@"), 0x7D9),
    26: key(ord("e"), ord("E"), 0x20AC, 0xFFFFFF),
    17: key(ord("8"), ord("("), ord("["), 0x0AC9),
}
#: us,de: the German group has AltGr characters where the English one has none.
US_GERMAN = {
    50: key(0xFFE1),
    92: key(0xFE03),
    38: key(ord("a"), ord("A"), second=(ord("a"), ord("A"), 0xE4, 0xC4)),
    26: key(ord("e"), ord("E"), second=(ord("e"), ord("E"), 0x20AC, 0x20AC)),
}

RUSSIAN_STATE = 1 << 13  # the second keyboard group, as the server sets it in the state
DUAL = {
    50: key(0xFFE1),
    38: key(ord("a"), ord("A"), second=(0x1000444, 0x1000424)),
}


class FakeDisplay:
    """A display whose keys are given as XKB has them, and which answers XKB lookups itself."""

    def __init__(self, keys: dict[int, tuple[int, ...]], state: int = 0) -> None:
        self.display = SimpleNamespace(info=SimpleNamespace(min_keycode=8, max_keycode=96))
        self.keys, self.state, self.queue = dict(keys), state, []
        self.sent = 0

    def get_keyboard_mapping(self, first: int, count: int) -> list[tuple[int, ...]]:
        return [self.keys.get(code, (0,) * 8) for code in range(first, first + count)]

    def open_xkb(self) -> "FakeDisplay":
        return self

    def close(self) -> None:
        pass

    def __call__(self, code: int, group: int, level: int) -> int:
        symbols = self.keys.get(code, ())
        index = 4 * group + level
        return symbols[index] if index < len(symbols) else 0

    def pending_events(self) -> int:
        return len(self.queue)

    def next_event(self) -> Any:
        return self.queue.pop(0)

    def screen(self) -> SimpleNamespace:
        return SimpleNamespace(
            root=SimpleNamespace(query_pointer=lambda: SimpleNamespace(mask=self.state))
        )

    def flush(self) -> None:
        self.sent += 1


def keyboard_for(display: FakeDisplay) -> X11Keyboard:
    return X11Keyboard(display, open_xkb=display.open_xkb)


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> list[tuple[int, int]]:
    events: list[tuple[int, int]] = []
    monkeypatch.setattr(
        x11.xtest, "fake_input", lambda display, kind, detail: events.append((kind, detail))
    )
    return events


def test_a_character_is_pressed_as_its_key_and_a_capital_with_shift(sent: list) -> None:
    display = FakeDisplay(US)
    keyboard = keyboard_for(display)

    assert [keyboard.has(character) for character in "aA2 @あ"] == [True] * 5 + [False]
    keyboard.press("a")
    keyboard.press("A")
    keyboard.release("A")
    keyboard.release("a")

    assert sent == [(DOWN, A), (DOWN, SHIFT), (DOWN, A), (UP, A), (UP, SHIFT), (UP, A)]
    # python-xlib keeps a request until something flushes it.
    assert display.sent == 4


def test_the_third_and_fourth_character_of_a_key_need_alt_gr(sent: list) -> None:
    keyboard = keyboard_for(FakeDisplay(GERMAN))

    assert keyboard._characters["€"] == (26, False, True, False)
    for character in "@™ä":
        keyboard.press(character)
        keyboard.release(character)

    assert sent == [
        (DOWN, ALT_GR), (DOWN, Q), (UP, Q), (UP, ALT_GR),
        (DOWN, ALT_GR), (DOWN, SHIFT), (DOWN, EIGHT), (UP, EIGHT), (UP, SHIFT), (UP, ALT_GR),
        (DOWN, ALT_GR), (DOWN, A), (UP, A), (UP, ALT_GR),
    ]  # fmt: skip


def test_the_second_group_finds_its_alt_gr_characters_when_the_first_has_none(sent: list) -> None:
    german = keyboard_for(FakeDisplay(US_GERMAN, state=RUSSIAN_STATE))

    assert [german.has(character) for character in "e€ä"] == [True, True, True]
    assert not keyboard_for(FakeDisplay(US_GERMAN)).has("€")
    german.press("€")
    german.release("€")
    german.press("e")
    german.release("e")

    assert sent == [
        (DOWN, ALT_GR), (DOWN, 26), (UP, 26), (UP, ALT_GR),
        (DOWN, 26), (UP, 26),
    ]  # fmt: skip


def test_a_key_of_one_group_is_typed_in_the_second_group(sent: list) -> None:
    keys = {**US_GERMAN, 65: key(0x20)}
    keyboard = keyboard_for(FakeDisplay(keys, state=RUSSIAN_STATE))

    assert keyboard.has(" ")
    keyboard.press(" ")
    keyboard.release(" ")

    assert sent == [(DOWN, 65), (UP, 65)]


def test_a_failed_reopen_leaves_the_old_keyboard_open() -> None:
    display = FakeDisplay(US)
    closed: list[str] = []
    opened: list[int] = []

    def open_xkb() -> FakeDisplay:
        opened.append(len(opened))
        if len(opened) == 2:
            raise OSError("no X display for XKB")
        xkb = FakeDisplay(US)
        xkb.close = lambda: closed.append(f"closed {len(opened)}")
        return xkb

    keyboard = X11Keyboard(display, open_xkb=open_xkb)
    display.queue.append(event.MappingNotify(request=0, first_keycode=38, count=1))

    with pytest.raises(OSError):
        keyboard.has("a")
    assert closed == []


def test_the_new_keyboard_opens_before_the_old_one_closes() -> None:
    display = FakeDisplay(US)
    log: list[str] = []

    def open_xkb() -> FakeDisplay:
        log.append("open")
        xkb = FakeDisplay(US)
        xkb.close = lambda: log.append("close")
        return xkb

    keyboard = X11Keyboard(display, open_xkb=open_xkb)
    log.clear()
    display.queue.append(event.MappingNotify(request=0, first_keycode=38, count=1))

    assert keyboard.has("a")
    assert log == ["open", "close"]


def test_caps_lock_counts_for_typed_text_and_not_for_shortcuts(sent: list) -> None:
    keyboard = keyboard_for(FakeDisplay(GERMAN, state=X.LockMask))

    for character in "aAä8@":
        keyboard.press(character, typing=True)
        keyboard.release(character)
    keyboard.press("a")
    keyboard.release("a")

    pressed = [detail for kind, detail in sent if kind == DOWN]
    assert pressed == [SHIFT, A, A, ALT_GR, SHIFT, A, EIGHT, ALT_GR, Q, A]


def test_release_is_false_for_a_character_that_is_not_down(sent: list) -> None:
    keyboard = keyboard_for(FakeDisplay(US))

    keyboard.press("a")
    assert keyboard.release("a")
    assert not keyboard.release("a")
    assert sent == [(DOWN, A), (UP, A)]


def test_a_key_that_pynput_lends_stays_out_of_the_keyboard(sent: list) -> None:
    display = FakeDisplay(US)
    keyboard = keyboard_for(display)
    assert not keyboard.has("あ")

    # pynput puts a character of no key on the first key without any, keycode 8 here.
    display.keys[8] = key(0x1003042)
    display.queue.append(event.MappingNotify(request=0, first_keycode=8, count=1))

    assert not keyboard.has("あ")


def test_a_new_layout_is_read_when_the_server_says_so(sent: list) -> None:
    display = FakeDisplay(US)
    keyboard = keyboard_for(display)
    assert not keyboard.has("ş")

    display.keys[38] = key(0x1BA, 0x1B8)
    display.queue.append(event.MappingNotify(request=0, first_keycode=38, count=1))

    assert not keyboard.has("a")
    assert keyboard.has("ş")
    keyboard.press("ş")
    keyboard.release("ş")
    assert sent == [(DOWN, A), (UP, A)]


def test_the_active_group_chooses_the_characters_and_a_switch_is_read(sent: list) -> None:
    display = FakeDisplay(DUAL, state=RUSSIAN_STATE)
    keyboard = keyboard_for(display)

    assert [keyboard.has(character) for character in "фa"] == [True, False]
    keyboard.press("ф")
    keyboard.release("ф")
    display.state = 0  # a switch without a MappingNotify event
    assert [keyboard.has(character) for character in "фa"] == [False, True]
    keyboard.press("a")
    keyboard.release("a")

    assert sent == [(DOWN, A), (UP, A), (DOWN, A), (UP, A)]


def test_what_no_key_can_choose_is_left_to_pynput() -> None:
    without_alt_gr = keyboard_for(
        FakeDisplay({50: key(0xFFE1), 17: key(ord("8"), ord("("), ord("["), 0x2122)})
    )
    without_shift = keyboard_for(
        FakeDisplay({92: key(0xFE03), 17: key(ord("8"), ord("("), ord("["), 0x2122)})
    )

    assert [without_alt_gr.has(character) for character in "8([™"] == [True, True, False, False]
    assert [without_shift.has(character) for character in "8([™"] == [True, False, True, False]


def test_a_letter_alone_brings_both_cases_and_void_is_nothing() -> None:
    assert x11._levels([0x51, 0, 0, 0]) == (0x71, 0x51, 0, 0)
    assert x11._levels([ord("7"), ord("/"), 0xFFFFFF, 0]) == (ord("7"), ord("/"), 0, 0)
    assert x11._levels([0xFFFFFF] * 4) == (0, 0, 0, 0)


def test_a_dead_key_and_a_key_of_no_character_are_no_characters() -> None:
    keyboard = keyboard_for(
        FakeDisplay({50: key(0xFFE1), 21: key(0xFE51, 0xFE50), 90: key(0xFFB1)})
    )

    assert not keyboard.has("\u0301")
    assert not keyboard.has("\u0300")
    assert not keyboard.has("1")


def test_the_unicode_of_a_key_symbol_is_its_character() -> None:
    assert x11._text(0x100048C) == "\u048c"
    assert x11._text(0x1BA) == "ş"
    assert x11._text(0xFFB1) == ""


class FakeKey(enum.Enum):
    shift = 1
    ctrl = 2
    enter = 3


class FakeKeyCode:
    @staticmethod
    def from_char(character: str) -> tuple[str, str]:
        return ("character", character)


def fake_pynput(monkeypatch: pytest.MonkeyPatch, events: list) -> None:
    class Controller:
        def press(self, key: Any) -> None:
            events.append(("pynput", "down", key))

        def release(self, key: Any) -> None:
            events.append(("pynput", "up", key))

        def type(self, text: str) -> None:
            events.append(("pynput", "type", text))

    package = ModuleType("pynput")
    package.keyboard = ModuleType("pynput.keyboard")
    package.keyboard.Key = FakeKey
    package.keyboard.KeyCode = FakeKeyCode
    package.keyboard.Controller = Controller
    package.mouse = ModuleType("pynput.mouse")
    package.mouse.Button = enum.IntEnum("Button", {"left": 0, "middle": 1, "right": 2})
    package.mouse.Controller = Controller
    modules = (
        ("pynput", package),
        ("pynput.keyboard", package.keyboard),
        ("pynput.mouse", package.mouse),
    )
    for name, module in modules:
        monkeypatch.setitem(sys.modules, name, module)


def test_the_backend_leaves_the_rest_to_pynput(monkeypatch: pytest.MonkeyPatch, sent: list) -> None:
    events: list = []
    fake_pynput(monkeypatch, events)
    display = FakeDisplay(US, state=X.LockMask)
    monkeypatch.setattr(input_module, "_x11_keyboard", lambda: keyboard_for(display))
    backend = input_module.PynputBackend()

    backend.type_character("a")
    backend.type_character("あ")
    backend.key_down("ctrl")
    backend.key_down("A")
    backend.key_up("A")
    backend.key_up("ctrl")

    # Typed text asks for its case also with Caps Lock on, a shortcut for the key itself.
    assert sent == [
        (DOWN, SHIFT),
        (DOWN, A),
        (UP, A),
        (UP, SHIFT),
        (DOWN, SHIFT),
        (DOWN, A),
        (UP, A),
        (UP, SHIFT),
    ]
    assert events == [
        ("pynput", "type", "あ"),
        ("pynput", "down", FakeKey.ctrl),
        ("pynput", "up", FakeKey.ctrl),
    ]


def test_without_the_extension_everything_goes_through_pynput(
    monkeypatch: pytest.MonkeyPatch, sent: list
) -> None:
    events: list = []
    fake_pynput(monkeypatch, events)
    monkeypatch.setattr(input_module, "_x11_keyboard", lambda: None)
    backend = input_module.PynputBackend()

    backend.type_character("a")
    backend.key_down("a")

    assert sent == []
    assert events == [("pynput", "type", "a"), ("pynput", "down", ("character", "a"))]
