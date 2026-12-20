"""Mouse and keyboard on macOS, sent as Quartz events.

pynput reads the keyboard layout with a call that macOS allows on the main thread only. Anywhere
else that call ends the whole process, so everything here works without it and from any thread.
"""

from __future__ import annotations

import os
import time

import Quartz
from AppKit import NSEvent

_MODIFIERS = {
    "shift": Quartz.kCGEventFlagMaskShift,
    "ctrl": Quartz.kCGEventFlagMaskControl,
    "alt": Quartz.kCGEventFlagMaskAlternate,
    "cmd": Quartz.kCGEventFlagMaskCommand,
    "fn": Quartz.kCGEventFlagMaskSecondaryFn,
}
#: System flags that describe a special key rather than inherited process state.
_SYSTEM_FLAGS = Quartz.kCGEventFlagMaskSecondaryFn | Quartz.kCGEventFlagMaskNumericPad
_KEYS = {
    "shift": 56, "ctrl": 59, "alt": 58, "cmd": 55, "fn": 63, "caps_lock": 57,
    "enter": 36, "tab": 48, "space": 49, "backspace": 51, "delete": 117, "esc": 53,
    "left": 123, "right": 124, "down": 125, "up": 126,
    "home": 115, "end": 119, "page_up": 116, "page_down": 121,
    "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97, "f7": 98, "f8": 100,
    "f9": 101, "f10": 109, "f11": 103, "f12": 111, "f13": 105, "f14": 107, "f15": 113,
    "f16": 106, "f17": 64, "f18": 79, "f19": 80, "f20": 90,
}  # fmt: skip
#: Letters on a US keyboard. macOS itself uses them for shortcuts when the layout has no Latin.
_US_LETTERS = dict(zip("asdfhgzxcv", range(10), strict=True)) | {
    "b": 11, "q": 12, "w": 13, "e": 14, "r": 15, "y": 16, "t": 17, "o": 31, "u": 32, "i": 34,
    "p": 35, "l": 37, "j": 38, "k": 40, "n": 45, "m": 46,
}  # fmt: skip
#: Button number, event for down, up and for moving while it is held.
_BUTTONS = {
    "left": (
        Quartz.kCGMouseButtonLeft,
        Quartz.kCGEventLeftMouseDown,
        Quartz.kCGEventLeftMouseUp,
        Quartz.kCGEventLeftMouseDragged,
    ),
    "right": (
        Quartz.kCGMouseButtonRight,
        Quartz.kCGEventRightMouseDown,
        Quartz.kCGEventRightMouseUp,
        Quartz.kCGEventRightMouseDragged,
    ),
    "middle": (
        Quartz.kCGMouseButtonCenter,
        Quartz.kCGEventOtherMouseDown,
        Quartz.kCGEventOtherMouseUp,
        Quartz.kCGEventOtherMouseDragged,
    ),
}


def _front_pid() -> int:
    options = Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements
    listed = Quartz.CGWindowListCopyWindowInfo(options, Quartz.kCGNullWindowID) or []
    return next(
        (
            int(entry["kCGWindowOwnerPID"])
            for entry in listed
            if not entry["kCGWindowLayer"] and int(entry["kCGWindowOwnerPID"]) != os.getpid()
        ),
        0,
    )


class MacBackend:
    keys = frozenset(_KEYS)

    def __init__(self) -> None:
        if not Quartz.CGPreflightPostEventAccess():
            Quartz.CGRequestPostEventAccess()
            raise PermissionError(
                "macOS does not let localdive use the mouse and keyboard. Open System Settings > "
                "Privacy & Security > Accessibility, switch on the app that started localdive, "
                "then try again."
            )
        self._source = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStateHIDSystemState)
        # Otherwise macOS ignores the real mouse for a quarter second after every event.
        Quartz.CGEventSourceSetLocalEventsSuppressionInterval(self._source, 0)
        self._flags = 0
        self._held: str | None = None
        self._place: tuple[int, int] | None = None
        self._characters: dict[str, tuple[int, int]] = {}
        self._characters_read = float("-inf")
        self._characters_command = 0

    def position(self) -> tuple[int, int]:
        place = Quartz.CGEventGetLocation(Quartz.CGEventCreate(None))
        return round(place.x), round(place.y)

    def move_to(self, x: int, y: int) -> None:
        self._place = (x, y)
        if self._held is None:
            self._mouse(Quartz.kCGEventMouseMoved, Quartz.kCGMouseButtonLeft)
        else:
            number, _, _, dragged = _BUTTONS[self._held]
            self._mouse(dragged, number)

    def mouse_down(self, button: str, clicks: int = 1) -> None:
        number, down, _, _ = _BUTTONS[button]
        self._mouse(down, number, clicks)
        self._held = button

    def mouse_up(self, button: str, clicks: int = 1) -> None:
        number, _, up, _ = _BUTTONS[button]
        self._held = None
        self._mouse(up, number, clicks)

    def scroll_by(self, dx: int, dy: int) -> None:
        event = Quartz.CGEventCreateScrollWheelEvent(
            self._source, Quartz.kCGScrollEventUnitLine, 2, dy * 3, -dx * 3
        )
        self._post(event, self._flags)

    def key_down(self, key: str) -> None:
        self._flags |= _MODIFIERS.get(key, 0)
        self._press(key, True)

    def key_up(self, key: str) -> None:
        self._flags &= ~_MODIFIERS.get(key, 0)
        self._press(key, False)

    def type_character(self, character: str) -> None:
        for down in (True, False):
            event = Quartz.CGEventCreateKeyboardEvent(self._source, 0, down)
            units = len(character.encode("utf-16-le")) // 2
            Quartz.CGEventKeyboardSetUnicodeString(event, units, character)
            self._post(event, 0, keyboard=True)

    def _press(self, key: str, down: bool) -> None:
        code, flags = _KEYS.get(key), 0
        if code is None:
            layout = self._layout()

            if key in layout:
                code, flags = layout[key]
            elif key in _US_LETTERS:
                code = _US_LETTERS[key]
            else:
                raise ValueError(f"The keyboard layout in use has no key for {key!r}.")
        event = Quartz.CGEventCreateKeyboardEvent(self._source, code, down)
        self._post(event, self._flags | flags, release=not down, keyboard=True)

    def _mouse(self, kind: int, button: int, clicks: int = 0) -> None:
        place = self._place or self.position()
        event = Quartz.CGEventCreateMouseEvent(self._source, kind, place, button)
        if clicks:
            Quartz.CGEventSetIntegerValueField(event, Quartz.kCGMouseEventClickState, clicks)
        self._post(event, self._flags)

    @staticmethod
    def _post(
        event: object, modifiers: int, *, release: bool = False, keyboard: bool = False
    ) -> None:
        # A new event carries the keyboard state and private flags of this process. Only the
        # documented system flags and the modifiers set by localdive may reach another app.
        kept = Quartz.CGEventGetFlags(event) & _SYSTEM_FLAGS
        if release:
            kept &= ~Quartz.kCGEventFlagMaskSecondaryFn
        Quartz.CGEventSetFlags(event, kept | modifiers)
        if keyboard and (pid := _front_pid()):
            Quartz.CGEventPostToPid(pid, event)
        else:
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)

    def _layout(self) -> dict[str, tuple[int, int]]:
        """Return key code and modifiers for every character the layout in use can type."""
        command = self._flags & _MODIFIERS["cmd"]
        if self._characters_command == command and time.monotonic() - self._characters_read < 1:
            return self._characters
        found: dict[str, tuple[int, int]] = {}
        for flags in (0, _MODIFIERS["shift"]):
            for code in range(51):
                event = Quartz.CGEventCreateKeyboardEvent(self._source, code, True)
                Quartz.CGEventSetFlags(event, command | flags)
                character = NSEvent.eventWithCGEvent_(event).characters()
                if character and character.isprintable():
                    found.setdefault(character, (code, flags))
        self._characters = found
        self._characters_read = time.monotonic()
        self._characters_command = command
        return found
