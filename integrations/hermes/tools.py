"""Tool handlers. Every handler takes ``(args, **kwargs)``, returns a JSON string and never raises.

The work happens in ``localdive.api``, the stable facade of the localdive package. This module only
validates the model's arguments, calls the matching function and turns any failure into JSON.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

_BUTTONS = {"left", "right", "middle"}
_DIRECTIONS = {"up", "down", "left", "right"}
_MODES = {"do", "show"}


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


def _api() -> Any:
    try:
        from localdive import api
    except Exception as exc:  # localdive missing or broken install
        raise RuntimeError(
            "localdive is not installed. Install it with: pip install localdive") from exc
    return api


def _text(args: dict, key: str, *, required: bool = False, default: str = "") -> str:
    value = args.get(key)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise ValueError(f"{key} is required")
        return default
    if not isinstance(value, str):
        raise ValueError(f"{key} must be a string")
    return value


def _int(args: dict, key: str, default: int, minimum: int, maximum: int) -> int:
    value = args.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{key} must be a number")
    number = int(value)
    if not minimum <= number <= maximum:
        raise ValueError(f"{key} must be between {minimum} and {maximum}")
    return number


def _float(args: dict, key: str, default: float, minimum: float, maximum: float) -> float:
    value = args.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{key} must be a number")
    number = float(value)
    if not minimum <= number <= maximum:
        raise ValueError(f"{key} must be between {minimum:g} and {maximum:g}")
    return number


def _flag(args: dict, key: str, default: bool = False) -> bool:
    value = args.get(key, default)
    if not isinstance(value, bool):
        raise ValueError(f"{key} must be true or false")
    return value


def _choice(args: dict, key: str, allowed: set[str], default: str | None = None) -> str:
    value = args.get(key, default)
    if not isinstance(value, str) or value not in allowed:
        raise ValueError(f"{key} must be one of: {', '.join(sorted(allowed))}")
    return value


def _optional_text(args: dict, key: str) -> str | None:
    value = _text(args, key)
    return value or None


def _message(exc: Exception) -> str:
    text = str(exc)
    return text if text else type(exc).__name__


def _safe(fn: Callable[[dict], Any]) -> Callable[..., str]:
    def handler(args: dict | None = None, **kwargs: Any) -> str:
        try:
            if not isinstance(args, dict):
                raise ValueError("tool arguments must be an object")
            return _json({"ok": True, "result": fn(args)})
        except Exception as exc:
            return _json({"ok": False, "error": _message(exc)})

    return handler


def screenshot(args: dict) -> Any:
    monitor = args.get("monitor")
    if monitor is not None:
        monitor = _int(args, "monitor", 0, 0, 16)
    return _api().screenshot(monitor=monitor, max_side=_int(args, "max_side", 1280, 64, 4096))


def locate(args: dict) -> Any:
    return _api().locate(target=_text(args, "target", required=True))


def click(args: dict) -> Any:
    target = _optional_text(args, "target")
    button = _choice(args, "button", _BUTTONS, "left")
    double = _flag(args, "double")
    if target is not None:
        return _api().click(target=target, button=button, double=double)
    if args.get("x") is None or args.get("y") is None:
        raise ValueError("give a target, or both x and y")
    return _api().click(x=_int(args, "x", 0, -100_000, 100_000),
                        y=_int(args, "y", 0, -100_000, 100_000),
                        button=button, double=double)


def type_text(args: dict) -> Any:
    return _api().type_text(text=_text(args, "text", required=True),
                            target=_optional_text(args, "target"),
                            enter=_flag(args, "enter"))


def press_keys(args: dict) -> Any:
    keys = args.get("keys")
    if not isinstance(keys, list) or not keys:
        raise ValueError("keys must be a non-empty list of key names")
    if not all(isinstance(key, str) and key.strip() for key in keys):
        raise ValueError("every entry in keys must be a non-empty string")
    return _api().press_keys(keys=[key.strip() for key in keys])


def scroll(args: dict) -> Any:
    return _api().scroll(direction=_choice(args, "direction", _DIRECTIONS),
                         amount=_int(args, "amount", 5, 1, 100),
                         target=_optional_text(args, "target"))


def open_what(args: dict) -> Any:
    return _api().open(what=_text(args, "what", required=True))


def point(args: dict) -> Any:
    return _api().point(target=_text(args, "target", required=True), note=_text(args, "note"))


def say(args: dict) -> Any:
    return _api().say(text=_text(args, "text", required=True))


def listen(args: dict) -> Any:
    return _api().listen(seconds=_float(args, "seconds", 8.0, 0.5, 120.0))


def run_task(args: dict) -> Any:
    return _api().run_task(goal=_text(args, "goal", required=True),
                           mode=_choice(args, "mode", _MODES, "do"),
                           max_steps=_int(args, "max_steps", 25, 1, 200))


def status(args: dict) -> Any:
    return _api().status()


HANDLERS = {
    "localdive_screenshot": _safe(screenshot),
    "localdive_locate": _safe(locate),
    "localdive_click": _safe(click),
    "localdive_type": _safe(type_text),
    "localdive_keys": _safe(press_keys),
    "localdive_scroll": _safe(scroll),
    "localdive_open": _safe(open_what),
    "localdive_point": _safe(point),
    "localdive_say": _safe(say),
    "localdive_listen": _safe(listen),
    "localdive_run_task": _safe(run_task),
    "localdive_status": _safe(status),
}
