"""Shortcuts on Windows, with RegisterHotKey."""

from __future__ import annotations

import ctypes
import threading
from collections.abc import Callable
from concurrent.futures import Future
from ctypes import byref, wintypes

from localdive.hotkeys import Callback, Hotkey, HotkeyError

_user32 = ctypes.WinDLL("user32", use_last_error=True)  # type: ignore[attr-defined]
_user32.GetMessageW.argtypes = [wintypes.LPMSG, wintypes.HWND, wintypes.UINT, wintypes.UINT]
_user32.GetAsyncKeyState.restype = wintypes.SHORT
_user32.VkKeyScanW.argtypes = [wintypes.WCHAR]
_user32.VkKeyScanW.restype = wintypes.SHORT
_user32.MapVirtualKeyExW.argtypes = [wintypes.UINT, wintypes.UINT, wintypes.HKL]
_user32.ToUnicodeEx.argtypes = [
    wintypes.UINT,
    wintypes.UINT,
    wintypes.LPVOID,
    wintypes.LPWSTR,
    ctypes.c_int,
    wintypes.UINT,
    wintypes.HKL,
]

_MODIFIERS = {"alt": 1, "ctrl": 2, "shift": 4, "cmd": 8}
_NO_REPEAT = 0x4000
_WM_QUIT, _WM_HOTKEY = 0x0012, 0x0312
_ALREADY_REGISTERED = 1409
_KEYS = {
    "backspace": 0x08, "tab": 0x09, "enter": 0x0D, "pause": 0x13, "caps_lock": 0x14, "esc": 0x1B,
    "space": 0x20, "page_up": 0x21, "page_down": 0x22, "end": 0x23, "home": 0x24, "left": 0x25,
    "up": 0x26, "right": 0x27, "down": 0x28, "print_screen": 0x2C, "insert": 0x2D,
    "delete": 0x2E, "menu": 0x5D, "num_lock": 0x90, "scroll_lock": 0x91,
    "media_volume_mute": 0xAD, "media_volume_down": 0xAE, "media_volume_up": 0xAF,
    "media_next": 0xB0, "media_previous": 0xB1, "media_play_pause": 0xB3,
} | {f"f{number}": 0x6F + number for number in range(1, 25)}  # fmt: skip


class Registration:
    """One shortcut. It belongs to localdive until close()."""

    def __init__(
        self, hotkey: Hotkey, on_press: Callback, on_release: Callback | None = None
    ) -> None:
        self._on_press, self._on_release = on_press, on_release
        self._code = _code(hotkey)
        if hotkey.modifiers >= {"ctrl", "alt"}:
            character = _typed_with_alt_gr(self._code, "shift" in hotkey.modifiers)
            if character:
                raise HotkeyError("hotkey_types", key=hotkey.text, character=character)
        self._modifiers = sum(_MODIFIERS[name] for name in hotkey.modifiers)
        self._closing = threading.Event()
        registered: Future[int] = Future()
        # Windows sends the shortcut to the thread that registered it.
        self._thread = threading.Thread(
            target=self._run, args=(registered,), name="localdive-hotkey", daemon=True
        )
        self._thread.start()
        error = registered.result()
        if error == _ALREADY_REGISTERED:
            raise HotkeyError("hotkey_taken", key=hotkey.text)
        if error:
            reason = ctypes.FormatError(error)  # type: ignore[attr-defined]
            raise HotkeyError("hotkeys_unavailable", reason=reason)

    def close(self) -> None:
        self._closing.set()
        _user32.PostThreadMessageW(self._thread.native_id, _WM_QUIT, 0, 0)
        self._thread.join()

    def _run(self, registered: Future[int]) -> None:
        message = wintypes.MSG()
        _user32.PeekMessageW(byref(message), None, 0, 0, 0)  # makes the queue that close() needs
        if not _user32.RegisterHotKey(None, 1, self._modifiers | _NO_REPEAT, self._code):
            registered.set_result(ctypes.get_last_error())  # type: ignore[attr-defined]
            return
        registered.set_result(0)
        try:
            while _user32.GetMessageW(byref(message), None, 0, 0) > 0:
                if message.message == _WM_HOTKEY:
                    self._on_press()
                    if self._on_release:
                        # Windows does not report the end.
                        while _is_down(self._code) and not self._closing.wait(0.02):
                            pass
                        self._on_release()
        finally:
            _user32.UnregisterHotKey(None, 1)  # gives the key back now, not when the thread ends


def key_state(key: str) -> Callable[[], bool]:
    """Return a function that tells whether the key is down."""
    code = _code(Hotkey(key, key, frozenset()))
    return lambda: _is_down(code)


def _code(hotkey: Hotkey) -> int:
    key = hotkey.key
    if key in _KEYS:
        return _KEYS[key]
    if key.isascii() and key.isalnum():
        return ord(key.upper())
    code = _user32.VkKeyScanW(key) if len(key) == 1 else -1
    if code == -1:
        raise HotkeyError("hotkey_missing_key", key=hotkey.text)
    return int(code & 0xFF)


def _typed_with_alt_gr(code: int, shift: bool) -> str:
    """The character of AltGr with this key, which is the same as Ctrl+Alt: ł on Polish keyboards.

    Looks at all keyboard layouts that the user has installed.
    """
    layouts = (wintypes.HKL * 32)()
    count = _user32.GetKeyboardLayoutList(32, layouts)
    state = (ctypes.c_ubyte * 256)()
    for pressed in [0x11, 0x12] + [0x10] * shift:
        state[pressed] = 0x80
    character = ctypes.create_unicode_buffer(8)
    for layout in layouts[:count]:
        scan = _user32.MapVirtualKeyExW(code, 0, layout)
        # The flag 4 leaves the accents alone that the user may be typing.
        if _user32.ToUnicodeEx(code, scan, state, character, 8, 4, layout):
            return character.value
    return ""


def _is_down(code: int) -> bool:
    return bool(_user32.GetAsyncKeyState(code) & 0x8000)
