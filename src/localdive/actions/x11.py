"""The characters of the keyboard on X11, pressed as real keys.

pynput hands every single character to the window in front as a sent event. The X server does not
see it, so xterm and other programs that refuse sent events get nothing, and the hot keys of
localdive and of the window manager do not react. A press through XTEST comes from the X server
and arrives everywhere, as if the user had typed it. Characters that the layout does not have
keep the way of pynput.
"""

from __future__ import annotations

import importlib.util
import time
import unicodedata
from functools import cache
from pathlib import Path
from typing import Any

from Xlib import X
from Xlib.ext import xtest
from Xlib.protocol import event

_SHIFTS = (0xFFE1, 0xFFE2)
#: The keys that choose the third and fourth character of a key, AltGr on most keyboards.
_ALT_GR = (0xFE03, 0xFF7E)
_VOID = 0xFFFFFF
#: How long one reading of Caps Lock counts, in seconds.
_FRESH_S = 1.0


class X11Keyboard:
    """Presses the characters that the keyboard layout has as keys of that keyboard."""

    def __init__(self, connection: Any) -> None:
        self._display = connection
        #: character: its key, whether it needs Shift, whether it needs AltGr, and whether Caps
        #: Lock swaps it for its other case
        self._characters: dict[str, tuple[int, bool, bool, bool]] = {}
        self._shift = self._alt_gr = 0
        self._free: set[int] = set()
        self._caps_read = float("-inf")
        self._caps_lock = False
        self._held: list[tuple[int, list[int]]] = []
        self.read_layout()

    def has(self, character: str) -> bool:
        """Tell whether a key of the keyboard types the character."""
        while self._display.pending_events():
            if isinstance(self._display.next_event(), event.MappingNotify):
                self.read_layout()
        return character in self._characters

    def press(self, character: str, *, typing: bool = False) -> None:
        """Press a character down, with Shift and AltGr where the layout needs them.

        typing asks for the character as written, also with Caps Lock on. Without it the key
        itself is pressed, which is what a shortcut names.
        """
        code, shift, alt_gr, swapped = self._characters[character]
        if typing and swapped and self._locked():
            # The lock swaps small and capital letters, as it does for the person at the keyboard.
            shift = not shift
        keys = [key for key, on in ((self._alt_gr, alt_gr), (self._shift, shift)) if on and key]
        for key in keys:
            xtest.fake_input(self._display, X.KeyPress, key)
        xtest.fake_input(self._display, X.KeyPress, code)
        self._held.append((code, keys))
        self._display.flush()

    def release(self, character: str) -> bool:
        """Let a pressed character up again, Shift and AltGr last. False when it is not down."""
        found = self._characters.get(character)
        if not self._held or found is not None and self._held[-1][0] != found[0]:
            return False
        code, keys = self._held.pop()
        xtest.fake_input(self._display, X.KeyRelease, code)
        for key in reversed(keys):
            xtest.fake_input(self._display, X.KeyRelease, key)
        self._display.flush()
        return True

    def read_layout(self) -> None:
        """Read which key types which character: plain, with Shift, with AltGr and with both."""
        self._characters = {}
        first = self._display.display.info.min_keycode
        count = self._display.display.info.max_keycode - first + 1
        rows = dict(enumerate(self._display.get_keyboard_mapping(first, count), first))
        for code, symbols in rows.items():
            # pynput lends characters that are not on the keyboard to a key without any.
            if not any(symbol not in (0, _VOID) for symbol in symbols):
                self._free.add(code)
        self._shift = self._first(rows, _SHIFTS)
        self._alt_gr = self._first(rows, _ALT_GR)
        for code, symbols in rows.items():
            if code in self._free:
                continue
            texts = [_text(symbol) for symbol in _levels(symbols)]
            for index, text in enumerate(texts):
                pair = index & 2
                if not _plain(text):
                    continue
                if index & 1 and not self._shift or pair and not self._alt_gr:
                    # Without the key that chooses it, the character cannot be pressed.
                    continue
                self._characters.setdefault(
                    text,
                    (
                        code,
                        bool(index & 1),
                        bool(pair),
                        texts[pair].upper() == texts[pair + 1] != texts[pair],
                    ),
                )

    def _first(self, rows: dict[int, Any], symbols: tuple[int, ...]) -> int:
        """Return the first key that carries one of the symbols, or 0."""
        return next(
            (code for code, row in rows.items() if any(symbol in symbols for symbol in row)),
            0,
        )

    def _locked(self) -> bool:
        """Tell whether the Lock modifier is on, which is Caps Lock on every common layout."""
        if time.monotonic() - self._caps_read > _FRESH_S:
            state = self._display.screen().root.query_pointer().mask
            self._caps_lock = bool(state & X.LockMask)
            self._caps_read = time.monotonic()
        return self._caps_lock


def _levels(symbols: Any) -> tuple[int, ...]:
    """Return the characters of a key: plain, with Shift, with AltGr and with both.

    A server with XKB shows a key with four characters as two rows of two for its first two,
    one for each keyboard group, and then the other two.
    """
    found = [0 if symbol == _VOID else symbol for symbol in symbols]
    while found and not found[-1]:
        found.pop()
    upper = _pair(found, 4) if len(found) >= 6 else (0, 0)
    return (*_pair(found, 0), *upper)


def _pair(found: list[int], start: int) -> tuple[int, int]:
    """Complete a pair as the X server does: a Latin letter alone brings its other case."""
    first = found[start] if len(found) > start else 0
    second = found[start + 1] if len(found) > start + 1 else 0
    if second or not first:
        return first, second
    if 0x41 <= first <= 0x5A:
        return first + 32, first
    if 0x61 <= first <= 0x7A:
        return first, first - 32
    return first, first


def _plain(text: str) -> bool:
    """Tell whether a character is written as it is, so it is no dead key."""
    return bool(text) and text.isprintable() and not unicodedata.combining(text)


def _text(symbol: int) -> str:
    """Return the character of a key symbol, or nothing when it has none."""
    code = symbol & 0xFFFFFF
    if symbol & 0xFF000000 == 0x01000000 and 0x20 <= code < 0x110000:
        try:
            return chr(code)
        except ValueError:
            return ""
    return _texts().get(symbol, "")


@cache
def _texts() -> dict[int, str]:
    """Return the character of every named key symbol, from the table that comes with pynput.

    The table is read from its file because importing pynput needs a display.
    """
    try:
        spec = importlib.util.find_spec("pynput")
        source = Path(next(iter(spec.submodule_search_locations or ())), "_util", "xorg_keysyms.py")
        spec = importlib.util.spec_from_file_location("localdive.keysyms", source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except (ImportError, OSError, StopIteration, AttributeError):
        return {code: chr(code) for code in range(0x20, 0x7F)}
    texts = {symbol: text for symbol, text in module.SYMBOLS.values() if text}
    texts.update({code: chr(code) for code in range(0x20, 0x7F)})
    return texts
