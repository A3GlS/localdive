"""Shortcuts on macOS: the hot keys of Carbon. They need no permission."""

from __future__ import annotations

import ctypes
import itertools
import threading
from collections.abc import Callable
from concurrent.futures import Future
from ctypes import byref, c_int32, c_uint32, c_ulong, c_void_p
from typing import Any

import objc
import Quartz
from AppKit import NSEvent
from PyObjCTools import AppHelper

from localdive.actions.macos import _KEYS, _US_LETTERS
from localdive.hotkeys import Callback, Hotkey, HotkeyError

_carbon = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
_MODIFIERS = {"cmd": 0x0100, "shift": 0x0200, "alt": 0x0800, "ctrl": 0x1000}


def _code_of(four: str) -> int:
    return int.from_bytes(four.encode(), "big")


class _EventType(ctypes.Structure):
    _fields_ = [("kind_of", c_uint32), ("kind", c_uint32)]


class _HotkeyId(ctypes.Structure):
    _fields_ = [("signature", c_uint32), ("number", c_uint32)]


_PRESSED, _RELEASED = 5, 6
_NOT_HANDLED = -9874
_numbers = itertools.count(1)
_Handler = ctypes.CFUNCTYPE(c_int32, c_void_p, c_void_p, c_void_p)
_carbon.GetEventDispatcherTarget.restype = c_void_p
_carbon.GetEventKind.argtypes = [c_void_p]
_carbon.GetEventParameter.argtypes = [
    c_void_p, c_uint32, c_uint32, c_void_p, c_ulong, c_void_p, c_void_p,
]  # fmt: skip
_carbon.InstallEventHandler.argtypes = [
    c_void_p, _Handler, c_ulong, c_void_p, c_void_p, c_void_p,
]  # fmt: skip
_carbon.RemoveEventHandler.argtypes = [c_void_p]
_carbon.RegisterEventHotKey.argtypes = [
    c_uint32, c_uint32, _HotkeyId, c_void_p, c_uint32, c_void_p,
]  # fmt: skip
_carbon.UnregisterEventHotKey.argtypes = [c_void_p]
_carbon.CopySymbolicHotKeys.argtypes = [c_void_p]


class Registration:
    """One shortcut. It belongs to localdive until close().

    macOS does not tell when another program has the same one, then both of them get it.
    """

    def __init__(
        self, hotkey: Hotkey, on_press: Callback, on_release: Callback | None = None
    ) -> None:
        self._on_press, self._on_release = on_press, on_release
        self._number = next(_numbers)
        self._reference, self._handler = c_void_p(), c_void_p()
        self._on_event = _Handler(self._handle)
        _on_main_thread(lambda: self._open(hotkey))

    def close(self) -> None:
        _on_main_thread(self._release)

    def _open(self, hotkey: Hotkey) -> None:
        code = _code(hotkey)
        modifiers = sum(_MODIFIERS[name] for name in hotkey.modifiers)
        if (code, modifiers) in _shortcuts_of_macos():
            raise HotkeyError("hotkey_system", key=hotkey.text)
        target = _carbon.GetEventDispatcherTarget()
        own = _HotkeyId(_code_of("ldiv"), self._number)
        if _carbon.RegisterEventHotKey(code, modifiers, own, target, 0, byref(self._reference)):
            raise HotkeyError("hotkey_taken", key=hotkey.text)
        keyboard = _code_of("keyb")
        kinds = (_EventType * 2)(_EventType(keyboard, _PRESSED), _EventType(keyboard, _RELEASED))
        _carbon.InstallEventHandler(target, self._on_event, 2, kinds, None, byref(self._handler))

    def _release(self) -> None:
        _carbon.UnregisterEventHotKey(self._reference)
        _carbon.RemoveEventHandler(self._handler)

    def _handle(self, call: Any, event: Any, data: Any) -> int:
        which = _HotkeyId()
        _carbon.GetEventParameter(
            event,
            _code_of("----"),
            _code_of("hkid"),
            None,
            ctypes.sizeof(which),
            None,
            byref(which),
        )
        if which.number != self._number:
            return _NOT_HANDLED
        if _carbon.GetEventKind(event) == _PRESSED:
            self._on_press()
        elif self._on_release:
            self._on_release()
        return 0


def key_state(key: str) -> Callable[[], bool]:
    """Return a function that tells whether the key is down."""
    code = _code(Hotkey(key, key, frozenset()))
    return lambda: Quartz.CGEventSourceKeyState(Quartz.kCGEventSourceStateHIDSystemState, code)


def _on_main_thread(work: Callable[[], None]) -> None:
    """Carbon works only there. Another thread needs the event loop of the overlay to run."""
    if threading.current_thread() is threading.main_thread():
        work()
        return
    done: Future[None] = Future()

    def run() -> None:
        try:
            done.set_result(work())
        except Exception as exc:
            done.set_exception(exc)

    AppHelper.callAfter(run)
    done.result()


def _shortcuts_of_macos() -> set[tuple[int, int]]:
    """Key code and modifiers of everything that is switched on in the system settings."""
    found = c_void_p()
    _carbon.CopySymbolicHotKeys(byref(found))
    return {
        (
            shortcut["kHISymbolicHotKeyCode"],
            shortcut["kHISymbolicHotKeyModifiers"] & sum(_MODIFIERS.values()),
        )
        for shortcut in objc.objc_object(c_void_p=found.value)
        if shortcut["kHISymbolicHotKeyEnabled"]
    }


def _code(hotkey: Hotkey) -> int:
    """The number of the key on the keyboard layout in use."""
    key = hotkey.key
    if key in _KEYS:
        return _KEYS[key]
    for code in range(51):
        event = Quartz.CGEventCreateKeyboardEvent(None, code, True)
        Quartz.CGEventSetFlags(event, 0)
        if NSEvent.eventWithCGEvent_(event).characters() == key:
            return code
    if key in _US_LETTERS:
        return _US_LETTERS[key]
    raise HotkeyError("hotkey_missing_key", key=hotkey.text)
