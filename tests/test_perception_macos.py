"""macOS window reading must not take keyboard focus from the target app."""

import sys

import pytest

if sys.platform != "darwin":
    pytest.skip("macOS only", allow_module_level=True)

import Quartz

import localdive.perception.macos as macos


def test_window_order_is_used_without_querying_keyboard_focus(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def keyboard_focus() -> object:
        raise AssertionError("querying keyboard focus deactivates the target app")

    entries = [
        {
            "kCGWindowNumber": pid,
            "kCGWindowLayer": 0,
            "kCGWindowOwnerPID": pid,
            "kCGWindowBounds": {"X": 0, "Y": 0, "Width": 100, "Height": 100},
            "kCGWindowOwnerName": name,
        }
        for pid, name in ((10, "Front"), (20, "Behind"))
    ]
    monkeypatch.setattr(macos.ax, "AXUIElementCreateSystemWide", keyboard_focus)
    monkeypatch.setattr(Quartz, "CGWindowListCopyWindowInfo", lambda *args: entries)

    found = macos.MacWindows().read()

    assert [window.focused for window, _ in found] == [True, False]
