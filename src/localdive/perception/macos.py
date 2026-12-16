"""Windows on a macOS desktop, read from the window server.

NSWorkspace and NSRunningApplication learn about other apps from the main run loop. A process
without one sees the same front app for ever, so nothing here asks them which app is in front.
"""

from __future__ import annotations

import ctypes
import os
import struct
import time
from pathlib import PurePath
from typing import Any

import ApplicationServices as ax
import objc
import Quartz
from AppKit import NSRunningApplication

from localdive.perception.windows import DesktopWindows, Window

_libproc = ctypes.CDLL("/usr/lib/libproc.dylib")
_services = ctypes.CDLL(
    "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"
)
#: Normal, floating, torn off and modal windows. The menu bar, the Dock and menus are above.
_LAYERS = range(0, 20)
AX_TIMEOUT = 1.0


class MacWindows(DesktopWindows):
    shells = frozenset({"Finder", "launchd"})

    def read(self) -> list[tuple[Window, bool]]:
        options = (
            Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements
        )
        listed = Quartz.CGWindowListCopyWindowInfo(options, Quartz.kCGNullWindowID) or []
        front = focused_app() or next(
            (int(entry["kCGWindowOwnerPID"]) for entry in listed if not entry["kCGWindowLayer"]), 0
        )
        found = []
        for entry in listed:
            layer, pid = int(entry["kCGWindowLayer"]), int(entry["kCGWindowOwnerPID"])
            if layer not in _LAYERS and pid != os.getpid():
                continue
            if not entry.get("kCGWindowAlpha", 1):
                continue
            bounds = entry["kCGWindowBounds"]
            focused = pid == front and layer in _LAYERS
            if focused:
                front = 0
            window = Window(
                id=int(entry["kCGWindowNumber"]),
                title=str(entry.get("kCGWindowName") or ""),
                app=str(entry.get("kCGWindowOwnerName") or ""),
                pid=pid,
                box=tuple(round(bounds[side]) for side in ("X", "Y", "Width", "Height")),
                focused=focused,
            )
            found.append((window, layer > 0))
        return found

    def activate(self, window: Window) -> bool:
        application, element = self._element(window)
        if element is not None:
            ax.AXUIElementPerformAction(element, "AXRaise")
            ax.AXUIElementSetAttributeValue(element, "AXMain", True)
        ax.AXUIElementSetAttributeValue(application, "AXFrontmost", True)
        # That has no effect while a system alert is in front, and this alone raises other windows.
        running = NSRunningApplication.runningApplicationWithProcessIdentifier_(window.pid)
        if running is not None:
            running.activateWithOptions_(2)
        # The keyboard moves at once, the stacking order a little later.
        deadline = time.monotonic() + 1
        while True:
            found = self.read()
            front = next((w for w, on_top in found if not on_top or w.id == window.id), window)
            if front.focused and front.id == window.id:
                return True
            if time.monotonic() >= deadline:
                # A sheet or dialog of the same app may be in front of its window.
                return front.focused and front.pid == window.pid
            time.sleep(0.02)

    def close(self, window: Window) -> bool:
        _, element = self._element(window)
        button = attribute(element, "AXCloseButton") if element is not None else None
        if button is None or ax.AXUIElementPerformAction(button, "AXPress"):
            return False
        return self._wait_gone(window)

    def minimize(self, window: Window) -> bool:
        _, element = self._element(window)
        if element is None or ax.AXUIElementSetAttributeValue(element, "AXMinimized", True):
            return False
        return self._wait_gone(window)

    def _element(self, window: Window) -> tuple[Any, Any | None]:
        application = ax.AXUIElementCreateApplication(window.pid)
        ax.AXUIElementSetMessagingTimeout(application, AX_TIMEOUT)
        element = next(
            (
                candidate
                for candidate in attribute(application, "AXWindows") or []
                if window_id(candidate) == window.id
            ),
            None,
        )
        return application, element

    def _wait_gone(self, window: Window) -> bool:
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            if window.id not in {found.id for found, _ in self.read()}:
                return True
            time.sleep(0.02)
        return window.id not in {found.id for found, _ in self.read()}

    def parent(self, pid: int) -> int:
        info = _process_info(pid)
        return struct.unpack_from("I", info, 4)[0] if info else 0

    def program(self, pid: int) -> str:
        path = ctypes.create_string_buffer(4096)
        _libproc.proc_pidpath(pid, path, len(path))
        return PurePath(os.fsdecode(path.value)).name

    def extra_launchers(self) -> list[int]:
        # macOS names the app in the environment, also when its helper started the shell.
        bundle = os.environ.get("__CFBundleIdentifier", "")  # noqa: SIM112
        running = NSRunningApplication.runningApplicationsWithBundleIdentifier_(bundle) or []
        return [int(app.processIdentifier()) for app in running] if bundle else []


def focused_app() -> int:
    """Return the process that has the keyboard, or 0 when macOS does not tell."""
    application = attribute(ax.AXUIElementCreateSystemWide(), "AXFocusedApplication")
    if application is None:
        return 0
    error, pid = ax.AXUIElementGetPid(application, None)
    return 0 if error else int(pid)


def attribute(element: Any, name: str) -> Any:
    error, value = ax.AXUIElementCopyAttributeValue(element, name, None)
    return None if error else value


def window_id(element: Any) -> int:
    """Return the window server's number of an accessibility window, or 0."""
    number = ctypes.c_uint32()
    pointer = ctypes.c_void_p(objc.pyobjc_id(element))
    error = _services._AXUIElementGetWindow(pointer, ctypes.byref(number))
    return 0 if error else number.value


def _process_info(pid: int) -> bytes:
    """Return proc_bsdshortinfo, the one record macOS gives about processes of other users."""
    info = ctypes.create_string_buffer(64)
    size = _libproc.proc_pidinfo(pid, 13, ctypes.c_uint64(0), info, len(info))
    return info.raw if size == len(info) else b""
