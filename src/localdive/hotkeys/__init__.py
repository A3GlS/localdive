"""The global shortcuts: the talk key, the key for the bar, and the stop key.

Every system has its own way to register a shortcut. localdive then gets this shortcut and
nothing else of what the user types, and the system says when another program has it. The stop
key is different: Escape belongs to every program, so localdive only looks whether it is down.
"""

from __future__ import annotations

import logging
import os
import re
import sys
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from platformdirs import user_data_dir

from localdive.config import config_path

DOUBLE_TAP_SECONDS = 0.6
MODIFIERS = frozenset({"ctrl", "alt", "shift", "cmd"})
#: The default shortcut, then those that take its place when it is not free. On Windows Ctrl+Alt is
#: AltGr: with L it types a character on 9 of 42 keyboard layouts, with Enter on none of them.
_DEFAULTS = {
    "push_to_talk": ("ctrl+alt+space", "ctrl+alt+shift+space", "ctrl+alt+shift+enter"),
    "text_box": ("ctrl+alt+l", "ctrl+shift+space", "ctrl+alt+enter"),
}
_LOOK = 0.025
"""Seconds between two looks at the stop key. A short tap lasts about 0.05."""

Callback = Callable[[], None]
log = logging.getLogger(__name__)

_REASONS = {
    "hotkey_invalid": "{key!r} is no shortcut. Join the keys with a plus, such as ctrl+alt+space",
    "hotkey_replaced": "{key} is not free on this computer, so localdive uses {new}",
    "hotkey_taken": "{key} is in use already",
    "hotkey_system": "macOS itself uses {key}, see System Settings > Keyboard > Keyboard Shortcuts",
    "hotkey_types": "{key} types {character} on this keyboard",
    "hotkey_missing_key": "This keyboard has no key for {key}",
    "hotkeys_wayland": "Wayland does not let programs set global shortcuts. Add one in the "
    "system settings that runs: localdive up",
    "hotkeys_unavailable": "Global shortcuts do not work here: {reason}",
}


class HotkeyError(RuntimeError):
    """Why a shortcut does not work, in words for the user. ``code`` and ``values`` are the same
    for a translation."""

    def __init__(self, code: str, **values: str) -> None:
        text = _REASONS[code].format(**values)
        if code.startswith("hotkey_"):
            text += f". Set another one under [hotkeys] in {config_path()}"
        super().__init__(text)
        self.code = code
        self.values = values


@dataclass(frozen=True)
class Hotkey:
    text: str = field(compare=False)
    """As the user wrote it."""
    key: str
    modifiers: frozenset[str]


def parse_hotkey(text: str) -> Hotkey:
    """Read "ctrl+alt+space": the modifiers first, the key itself last."""
    from localdive.actions.input import KEY_NAMES

    names = []
    for part in text.lower().split("+"):
        name = re.sub(r"[\s_-]", "", part) or part.strip()
        name = KEY_NAMES.get(name, name)
        names.append("cmd" if name == "win" else name)
    *modifiers, key = names
    known = len(key) == 1 or key in KEY_NAMES.values() or re.fullmatch(r"f\d\d?|end", key)
    if not known or key in MODIFIERS or not MODIFIERS.issuperset(modifiers):
        raise HotkeyError("hotkey_invalid", key=text)
    return Hotkey(text, key, frozenset(modifiers))


class GlobalHotkeys:
    """Runs the callbacks when the user presses the shortcuts in any program.

    They run on a thread of their own, on macOS on the main thread. An empty shortcut is off.
    """

    def __init__(
        self,
        *,
        ptt: str = _DEFAULTS["push_to_talk"][0],
        textbox: str = _DEFAULTS["text_box"][0],
        stop: str = "escape",
        double_tap: float = DOUBLE_TAP_SECONDS,
        on_ptt_press: Callback | None = None,
        on_ptt_release: Callback | None = None,
        on_textbox: Callback | None = None,
        on_stop: Callback | None = None,
    ) -> None:
        self.active: dict[str, str] = {}
        """The shortcuts that work after start(), by their name in the configuration. What the
        bar and the tray should show."""
        self._wanted = [
            ("push_to_talk", ptt, on_ptt_press, on_ptt_release),
            ("text_box", textbox, on_textbox, None),
        ]
        self._stop_key = stop
        self._double_tap = double_tap
        self._on_stop = on_stop
        self._registrations: list[Any] = []
        self._stopping = threading.Event()

    @staticmethod
    def defaults() -> dict[str, str]:
        """The shipped hotkeys for this platform (macOS names the Alt key Option)."""
        ptt = "ctrl+option+space" if sys.platform == "darwin" else "ctrl+alt+space"
        return {"ptt": ptt, "textbox": "ctrl+alt+l", "stop": "escape"}

    def start(self) -> list[HotkeyError]:
        """Register the shortcuts. Returns what the user has to read, it is in the log as well."""
        problems: list[HotkeyError] = []
        once: list[HotkeyError] = []
        try:
            system = _system()
            wanted = [(_choices(name, text), name, *calls) for name, text, *calls in self._wanted]
            # What the user chose goes first, a default can make room for it.
            for choices, name, on_press, on_release in sorted(
                wanted, key=lambda item: len(item[0])
            ):
                if on_press is None or not choices[0].strip():
                    continue
                problem = self._register(system, choices, name, on_press, on_release)
                if problem is not None:
                    (once if len(choices) > 1 else problems).append(problem)
            if self._on_stop is not None:
                key, text = "esc", "escape"
                try:
                    key, text = parse_hotkey(self._stop_key).key, self._stop_key
                except HotkeyError as exc:
                    problems.append(exc)
                pressed = system.key_state(key)
                threading.Thread(
                    target=self._watch, args=(pressed,), name="localdive-stop-key", daemon=True
                ).start()
                self.active["stop"] = text
        except HotkeyError as exc:
            once.append(exc)
        news = problems + _news(once)
        for problem in news:
            log.warning("%s", problem)
        return news

    def stop(self) -> None:
        self._stopping.set()
        self.active.clear()
        while self._registrations:
            self._registrations.pop().close()

    def _register(
        self,
        system: Any,
        choices: tuple[str, ...],
        name: str,
        on_press: Callback,
        on_release: Callback | None,
    ) -> HotkeyError | None:
        """Take the first choice that is free. Returns what is wrong with the one before."""
        first: HotkeyError | None = None
        for text in choices:
            try:
                registration = system.Registration(parse_hotkey(text), on_press, on_release)
            except HotkeyError as exc:
                if exc.code == "hotkeys_unavailable":
                    raise  # No other key would work either.
                first = first or exc
                continue
            self._registrations.append(registration)
            self.active[name] = text
            if first is not None:
                log.info("%s", first)
                return HotkeyError("hotkey_replaced", key=choices[0], new=text)
            break
        return first

    def _watch(self, pressed: Callable[[], bool]) -> None:
        assert self._on_stop is not None
        last, was_down = float("-inf"), False
        while not self._stopping.wait(_LOOK):
            down = pressed()
            if down and not was_down:
                now = time.monotonic()
                if now - last <= self._double_tap:
                    now = float("-inf")
                    self._on_stop()
                last = now
            was_down = down


def _system() -> Any:
    if sys.platform == "win32":
        from localdive.hotkeys import windows

        return windows
    if sys.platform == "darwin":
        from localdive.hotkeys import macos

        return macos
    if os.environ.get("WAYLAND_DISPLAY"):
        raise HotkeyError("hotkeys_wayland")
    from localdive.hotkeys import x11

    return x11


def _choices(name: str, text: str) -> tuple[str, ...]:
    """Only a default has alternatives. ``localdive setup`` writes the defaults into the
    configuration as well, so the file does not tell whether somebody chose one."""
    default, *others = _DEFAULTS[name]
    with suppress(HotkeyError):
        if parse_hotkey(text) == parse_hotkey(default):
            return (text, *others)
    return (text,)


def _news(problems: list[HotkeyError]) -> list[HotkeyError]:
    """Leave out what the user has read at the last start."""
    path = Path(user_data_dir("localdive")) / "shortcuts.txt"
    texts = [str(problem) for problem in problems]
    told: list[str] = []
    with suppress(OSError):
        told = path.read_text(encoding="utf-8").splitlines()
    if texts != told:
        with suppress(OSError):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("\n".join(texts), encoding="utf-8")
    return [problem for problem in problems if str(problem) not in told]
