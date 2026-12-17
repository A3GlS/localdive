"""Shortcuts on X11: the X server sends a grabbed key to localdive only."""

from __future__ import annotations

import os
import select
import threading
from collections.abc import Callable
from typing import Any

from Xlib import XK, X
from Xlib.display import Display
from Xlib.error import BadAccess, CatchError, DisplayError

from localdive.hotkeys import Callback, Hotkey, HotkeyError

_MODIFIERS = {
    "ctrl": X.ControlMask,
    "alt": X.Mod1Mask,
    "shift": X.ShiftMask,
    "cmd": X.Mod4Mask,
}
#: Num Lock and Caps Lock count as modifiers, the shortcut has to work with and without them.
_LOCKS = (0, X.LockMask, X.Mod2Mask, X.LockMask | X.Mod2Mask)
_NAMES = {
    "enter": "Return",
    "esc": "Escape",
    "tab": "Tab",
    "backspace": "BackSpace",
    "page_up": "Prior",
    "page_down": "Next",
    "print_screen": "Print",
    "space": "space",
}


class Registration:
    """One shortcut. It belongs to localdive until close()."""

    def __init__(
        self, hotkey: Hotkey, on_press: Callback, on_release: Callback | None = None
    ) -> None:
        self._on_press, self._on_release = on_press, on_release
        self._display = _connect()
        try:
            self._code = _code(self._display, hotkey)
            self._grab(hotkey)
        except HotkeyError:
            self._display.close()  # gives back what was grabbed
            raise
        self._wake, self._close = os.pipe()
        self._thread = threading.Thread(target=self._run, name="localdive-hotkey", daemon=True)
        self._thread.start()

    def close(self) -> None:
        os.close(self._close)
        self._thread.join()

    def _grab(self, hotkey: Hotkey) -> None:
        modifiers = sum(_MODIFIERS[name] for name in hotkey.modifiers)
        root = self._display.screen().root
        taken = CatchError(BadAccess)
        for locks in _LOCKS:
            root.grab_key(
                self._code,
                modifiers | locks,
                False,
                X.GrabModeAsync,
                X.GrabModeAsync,
                onerror=taken,
            )
        self._display.sync()
        if taken.get_error():
            raise HotkeyError("hotkey_taken", key=hotkey.text)

    def _run(self) -> None:
        held = False
        while self._wake not in select.select([self._display, self._wake], [], [])[0]:
            while self._display.pending_events():
                event = self._display.next_event()
                if event.type not in {X.KeyPress, X.KeyRelease} or event.detail != self._code:
                    continue
                # A key that repeats sends a release before every press.
                down = event.type == X.KeyPress or _is_down(self._display, self._code)
                if down and not held:
                    self._on_press()
                elif held and not down and self._on_release:
                    self._on_release()
                held = down
        if held and self._on_release:
            self._on_release()
        self._display.close()
        os.close(self._wake)


def key_state(key: str) -> Callable[[], bool]:
    """Return a function that tells whether the key is down."""
    display = _connect()
    code = _code(display, Hotkey(key, key, frozenset()))
    return lambda: _is_down(display, code)


def _connect() -> Display:
    try:
        return Display()
    except (DisplayError, OSError) as exc:
        raise HotkeyError("hotkeys_unavailable", reason=str(exc)) from exc


def _code(display: Any, hotkey: Hotkey) -> int:
    key = hotkey.key
    if len(key) == 1:
        symbol = ord(key) if ord(key) < 256 else 0x1000000 + ord(key)
    else:
        symbol = XK.string_to_keysym(_NAMES.get(key, key.title()))
    codes = list(display.keysym_to_keycodes(symbol))
    if not codes:
        raise HotkeyError("hotkey_missing_key", key=hotkey.text)
    return int(codes[0][0])


def _is_down(display: Any, code: int) -> bool:
    return bool(display.query_keymap()[code // 8] >> code % 8 & 1)
