import sys
import types
from types import SimpleNamespace

import pytest

from localdive.hotkeys import (
    GlobalHotkeys,
    Hotkey,
    HotkeyError,
    HotkeyMatcher,
    key_name,
    parse_hotkey,
)

CTRL, ALT, SPACE, L, ESC = (
    SimpleNamespace(name="ctrl"),
    SimpleNamespace(name="alt_l"),
    SimpleNamespace(char=" "),
    SimpleNamespace(char="L"),
    SimpleNamespace(name="esc"),
)


# ---------------------------------------------------------------- parsing


def test_parse_chords_and_single_keys() -> None:
    assert parse_hotkey("ctrl+alt+space") == Hotkey("space", frozenset({"ctrl", "alt"}))
    assert parse_hotkey("Ctrl+Option+Space") == Hotkey("space", frozenset({"ctrl", "alt"}))
    assert parse_hotkey("Escape") == Hotkey("esc", frozenset())
    assert parse_hotkey("  ctrl + alt + l ") == Hotkey("l", frozenset({"ctrl", "alt"}))
    assert parse_hotkey("ctrl+alt+space").keys == frozenset({"ctrl", "alt", "space"})


@pytest.mark.parametrize(
    "spec",
    ["", "   ", "+", "ctrl", "ctrl+alt", "a+b", "ctrl+unknown+x", "ctrl++"],
)
def test_invalid_hotkeys(spec: str) -> None:
    with pytest.raises(HotkeyError):
        parse_hotkey(spec)


def test_key_name_normalises_pynput_keys() -> None:
    assert key_name(SimpleNamespace(name="ctrl_r")) == "ctrl"
    assert key_name(SimpleNamespace(name="alt")) == "alt"
    assert key_name(SimpleNamespace(name="esc")) == "esc"
    assert key_name(SimpleNamespace(char=" ")) == "space"
    assert key_name(SimpleNamespace(char="L")) == "l"
    assert key_name(SimpleNamespace(char="1")) == "1"
    assert key_name(SimpleNamespace(char=None, vk=65)) == ""
    assert key_name(SimpleNamespace(char="\t")) == ""
    assert key_name(object()) == ""


def test_platform_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "darwin")
    assert GlobalHotkeys.defaults() == {
        "ptt": "ctrl+option+space",
        "textbox": "ctrl+alt+l",
        "stop": "escape",
    }
    monkeypatch.setattr(sys, "platform", "win32")
    assert GlobalHotkeys.defaults() == {
        "ptt": "ctrl+alt+space",
        "textbox": "ctrl+alt+l",
        "stop": "escape",
    }
    # Both spellings are the same chord.
    assert parse_hotkey("ctrl+option+space") == parse_hotkey("ctrl+alt+space")


# ---------------------------------------------------------------- matcher


class Journal:
    def __init__(self, matcher: HotkeyMatcher) -> None:
        self.matcher = matcher
        self.entries: list[str] = []
        self.clock = 0.0

    def press(self, name: str) -> None:
        for callback in self.matcher.press(name):
            callback()

    def release(self, name: str) -> None:
        for callback in self.matcher.release(name):
            callback()


@pytest.fixture
def journal() -> Journal:
    journal = Journal(HotkeyMatcher())
    matcher = journal.matcher
    matcher._clock = lambda: journal.clock  # noqa: SLF001
    matcher.add(
        parse_hotkey("ctrl+alt+space"),
        lambda: journal.entries.append("ptt down"),
        lambda: journal.entries.append("ptt up"),
    )
    matcher.add(parse_hotkey("ctrl+alt+l"), lambda: journal.entries.append("textbox"))
    matcher.add_double_tap(parse_hotkey("escape"), 0.6, lambda: journal.entries.append("stop"))
    return journal


def test_chord_fires_once_and_releases_on_key_up(journal: Journal) -> None:
    journal.press("ctrl")
    journal.press("alt")
    journal.press("space")
    journal.press("space")  # key auto-repeat while held
    journal.release("space")
    journal.release("alt")
    journal.release("ctrl")

    assert journal.entries == ["ptt down", "ptt up"]


def test_chord_releases_when_a_modifier_goes_first(journal: Journal) -> None:
    journal.press("ctrl")
    journal.press("alt")
    journal.press("space")
    journal.release("ctrl")

    assert journal.entries == ["ptt down", "ptt up"]
    journal.press("space")  # ctrl is gone, so this is a bare space
    assert journal.entries == ["ptt down", "ptt up"]


def test_modifier_subset_does_not_fire_the_chord(journal: Journal) -> None:
    journal.press("ctrl")
    journal.press("space")
    journal.press("alt")
    journal.press("l")

    assert journal.entries == ["textbox"]


def test_extra_modifier_still_fires(journal: Journal) -> None:
    journal.press("shift")
    journal.press("ctrl")
    journal.press("alt")
    journal.press("space")

    assert journal.entries == ["ptt down"]
    assert journal.matcher.pressed == frozenset({"shift", "ctrl", "alt"})


def test_double_escape_fires_stop_within_the_window(journal: Journal) -> None:
    journal.press("esc")
    journal.release("esc")
    journal.press("esc")

    assert journal.entries == ["stop"]

    journal.release("esc")
    journal.press("esc")
    journal.release("esc")
    assert journal.entries == ["stop"]  # a single tap after the stop does nothing


def test_slow_escape_taps_do_not_fire(journal: Journal) -> None:
    journal.press("esc")
    journal.release("esc")
    journal.clock = 0.7
    journal.press("esc")
    journal.release("esc")

    assert journal.entries == []
    journal.clock = 1.0
    journal.press("esc")
    assert journal.entries == ["stop"]


def test_double_tap_window_is_configurable() -> None:
    clock = [0.0]
    matcher = HotkeyMatcher(clock=lambda: clock[0])
    fired: list[int] = []
    matcher.add_double_tap(parse_hotkey("escape"), 2.0, lambda: fired.append(1))

    for callback in matcher.press("esc"):
        callback()
    clock[0] = 1.5
    for callback in matcher.press("esc"):
        callback()
    assert fired == [1]


def test_reset_releases_a_hotkey_that_is_held(journal: Journal) -> None:
    journal.press("ctrl")
    journal.press("alt")
    journal.press("space")

    for callback in journal.matcher.reset():
        callback()

    assert journal.entries == ["ptt down", "ptt up"]
    assert journal.matcher.pressed == frozenset()
    journal.release("space")
    assert journal.entries == ["ptt down", "ptt up"]


def test_callbacks_are_returned_not_called() -> None:
    matcher = HotkeyMatcher()
    matcher.add(parse_hotkey("a"), lambda: None, lambda: None)
    assert matcher.press("a") != []
    assert matcher.release("a") != []
    assert matcher.release("a") == []


# ---------------------------------------------------------------- pynput bridge


class FakeListener:
    instances: list["FakeListener"] = []
    die_on_start: Exception | None = None

    def __init__(self, on_press=None, on_release=None, **kwargs: object) -> None:
        self.on_press = on_press
        self.on_release = on_release
        self.alive = False
        self.stopped = False
        self.joined: list[float | None] = []
        FakeListener.instances.append(self)

    def canonical(self, key: object) -> object:
        return key

    def start(self) -> None:
        if FakeListener.die_on_start is not None:
            raise FakeListener.die_on_start
        self.alive = True

    def is_alive(self) -> bool:
        return self.alive

    def stop(self) -> None:
        self.stopped = True
        self.alive = False

    def join(self, timeout: float | None = None) -> None:
        self.joined.append(timeout)
        if not self.alive and FakeListener.die_on_start is not None:
            raise FakeListener.die_on_start


@pytest.fixture
def fake_pynput(monkeypatch: pytest.MonkeyPatch) -> type[FakeListener]:
    FakeListener.instances = []
    FakeListener.die_on_start = None
    package = types.ModuleType("pynput")
    keyboard = types.ModuleType("pynput.keyboard")
    keyboard.Listener = FakeListener  # type: ignore[attr-defined]
    package.keyboard = keyboard  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pynput", package)
    monkeypatch.setitem(sys.modules, "pynput.keyboard", keyboard)
    return FakeListener


def test_callbacks_are_reachable_from_the_config_object(fake_pynput: type[FakeListener]) -> None:
    hotkeys_ = GlobalHotkeys(ptt="ctrl+alt+space", textbox="ctrl+alt+l", stop="escape")
    assert hotkeys_.running is False
    assert hotkeys_.ptt_hotkey == Hotkey("space", frozenset({"ctrl", "alt"}))
    assert hotkeys_.textbox_hotkey == Hotkey("l", frozenset({"ctrl", "alt"}))
    assert hotkeys_.stop_hotkey == Hotkey("esc", frozenset())
    assert hotkeys_.double_tap == 0.6


def test_invalid_config_is_rejected() -> None:
    with pytest.raises(HotkeyError, match="cannot be a modifier"):
        GlobalHotkeys(ptt="space+ctrl")
    with pytest.raises(HotkeyError, match="not a modifier"):
        GlobalHotkeys(ptt="x+y")


def test_simulated_key_events_drive_the_callbacks(fake_pynput: type[FakeListener]) -> None:
    log: list[str] = []
    hotkeys_ = GlobalHotkeys(
        on_ptt_press=lambda: log.append("down"),
        on_ptt_release=lambda: log.append("up"),
        on_textbox=lambda: log.append("textbox"),
        on_stop=lambda: log.append("stop"),
    )
    hotkeys_.start()
    hotkeys_.start()  # idempotent, one listener only
    assert len(FakeListener.instances) == 1
    assert hotkeys_.running is True
    listener = FakeListener.instances[0]

    listener.on_press(CTRL)
    listener.on_press(ALT)
    listener.on_press(SPACE)
    listener.on_release(ALT)  # the chord breaks before the main key goes up
    listener.on_release(SPACE)
    listener.on_release(CTRL)
    listener.on_press(CTRL)
    listener.on_press(ALT)
    listener.on_press(L)
    listener.on_release(L)
    listener.on_release(ALT)
    listener.on_release(CTRL)
    listener.on_press(ESC)
    listener.on_release(ESC)
    listener.on_press(ESC)
    listener.on_release(ESC)

    assert log == ["down", "up", "textbox", "stop"]

    hotkeys_.stop()
    hotkeys_.stop()  # idempotent
    assert listener.stopped is True
    assert hotkeys_.running is False
    assert FakeListener.instances[-1] is listener


def test_stop_releases_a_push_to_talk_key_that_is_still_held(
    fake_pynput: type[FakeListener],
) -> None:
    log: list[str] = []
    hotkeys_ = GlobalHotkeys(on_ptt_release=lambda: log.append("up"))
    hotkeys_.start()
    listener = FakeListener.instances[0]
    listener.on_press(CTRL)
    listener.on_press(ALT)
    listener.on_press(SPACE)

    hotkeys_.stop()

    assert log == ["up"]


def test_start_failure_is_reported(fake_pynput: type[FakeListener]) -> None:
    FakeListener.die_on_start = RuntimeError("X connection failed")
    hotkeys_ = GlobalHotkeys()

    with pytest.raises(HotkeyError, match="X connection failed"):
        hotkeys_.start()
    assert hotkeys_.running is False


def test_missing_pynput_backend_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "pynput.keyboard", None)

    with pytest.raises(HotkeyError, match="unavailable"):
        GlobalHotkeys().start()
