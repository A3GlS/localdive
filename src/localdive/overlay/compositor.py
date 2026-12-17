"""Detect whether an X11 compositing manager owns the ``_NET_WM_CM_S<n>`` selection.

Per-pixel alpha (``WA_TranslucentBackground``) only works on X11 when a compositor
is running; without one the overlay windows paint opaque black. This module answers
that question without a Qt dependency so ``localdive doctor`` can report it too.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import os
import re
import sys


def _screen_number(display: str) -> int:
    """Screen index from a DISPLAY value such as ``:99`` or ``host:0.1`` (default 0)."""
    match = re.search(r":\d+(?:\.(\d+))?$", display.strip())
    if match is None or match.group(1) is None:
        return 0
    return int(match.group(1))


def x11_compositor_running(display: str | None = None) -> bool | None:
    """True/False when the answer is known, None when it cannot be determined.

    None covers non-Linux platforms, a missing DISPLAY, a missing libX11, and a
    display that cannot be opened; callers should keep their current behaviour
    in that case instead of assuming either way.
    """
    if sys.platform != "linux":
        return None
    display = os.environ.get("DISPLAY", "") if display is None else display
    if not display:
        return None
    library = ctypes.util.find_library("X11")
    if library is None:
        return None
    try:
        x11 = ctypes.CDLL(library)
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XInternAtom.restype = ctypes.c_ulong
        x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        x11.XGetSelectionOwner.restype = ctypes.c_ulong
        x11.XGetSelectionOwner.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
        handle = x11.XOpenDisplay(display.encode())
        if not handle:
            return None
        try:
            atom = x11.XInternAtom(handle, f"_NET_WM_CM_S{_screen_number(display)}".encode(), False)
            if not atom:
                return None
            return bool(x11.XGetSelectionOwner(handle, atom))
        finally:
            x11.XCloseDisplay(handle)
    except (OSError, AttributeError, ValueError):
        return None
