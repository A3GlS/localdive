"""Opt-in, single-monitor Wayland check. No X11 fallback, retries or saved frames."""

from __future__ import annotations

import os
import secrets
import sys
import time
from collections.abc import Callable
from contextlib import suppress
from typing import Any

BUS = "org.freedesktop.portal.Desktop"
PATH = "/org/freedesktop/portal/desktop"
REMOTE = "org.freedesktop.portal.RemoteDesktop"
CAST = "org.freedesktop.portal.ScreenCast"


def check(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def exercise(
    send: Callable[..., None],
    matches: Callable[[int], bool],
    focused: Callable[[], bool],
    hovered: Callable[[], bool],
    clicked: Callable[[], bool],
    value: Callable[[], str],
    node: int,
    size: tuple[int, int],
    token: str,
) -> None:
    """Never replay input. The window paints a new marker only for the exact token."""
    width, height = size
    check(width > 0 and height > 0, "Missing logical monitor size")
    check(matches(0) and focused() and not clicked() and not value(), "Target not ready")
    send("PointerMotionAbsolute", "udd", node, width / 2, height / 2)
    check(hovered() and focused() and not clicked(), "Lost target before click")
    send("PointerButton", "iu", 0x110, 1)
    send("PointerButton", "iu", 0x110, 0)
    check(clicked() and focused() and not value(), "Click not confirmed")
    for i, key in enumerate(token):
        check(focused() and value() == token[:i], "Focus or text changed")
        send("KeyboardKeysym", "iu", ord(key), 1)
        send("KeyboardKeysym", "iu", ord(key), 0)
    check(value() == token, "Text not confirmed")
    check(matches(1) and focused() and value() == token, "No fresh confirmation frame")


def run() -> None:
    check(sys.platform == "linux" and bool(os.getenv("WAYLAND_DISPLAY")), "Need Wayland")
    import gi

    gi.require_version("Gdk", "3.0")
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gst", "1.0")
    from gi.repository import Gdk, Gio, GLib, Gst, Gtk

    Gst.init(None)
    display = Gdk.Display.get_default()
    check(display is not None and "Wayland" in type(display).__name__, "Need native GTK")
    check(display.get_n_monitors() == 1, "Use one monitor")
    check(Gst.ElementFactory.find("pipewiresrc") is not None, "Install gst-plugin-pipewire")
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    variant = GLib.Variant
    session = ""
    pipeline = None
    fd = -1
    token = secrets.token_hex(4)
    # Independent panel colours per attempt, with disjoint before/after green ranges.
    colours = [
        [
            (secrets.randbelow(192) + 32, base + secrets.randbelow(64), secrets.randbelow(192) + 32)
            for _ in range(2)
        ]
        for base in (24, 168)
    ]
    window = Gtk.Window()
    entry = Gtk.Entry()
    entry.set_alignment(0.5)
    entry.set_placeholder_text("Portal test — do not type or switch windows")
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    panels = [Gtk.EventBox(), Gtk.EventBox()]
    box.pack_start(panels[0], True, True, 0)
    box.pack_start(entry, False, False, 0)
    box.pack_start(panels[1], True, True, 0)
    window.add(box)
    moves: list[float] = []
    entry.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
    entry.connect("leave-notify-event", lambda *_: moves.clear())
    entry.connect("focus-out-event", lambda *_: moves.clear())
    entry.connect("motion-notify-event", lambda _, event: moves.append(event.x))
    clicks: list[int] = []
    entry.connect("button-press-event", lambda _, event: clicks.append(event.button))

    def paint(index: int) -> None:
        for panel, (r, g, b) in zip(panels, colours[index], strict=True):
            panel.override_background_color(0, Gdk.RGBA(r / 255, g / 255, b / 255, 1))

    def wait(test: Callable[[], bool], seconds: float = 3) -> bool:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            context = GLib.MainContext.default()
            while context.pending() and time.monotonic() < deadline:
                context.iteration(False)
            if test():
                return True
            time.sleep(0.005)
        return False

    def call(iface: str, name: str, args: Any, path: str = PATH) -> Any:
        return bus.call_sync(BUS, path, iface, name, args, None, 0, 5000, None).unpack()

    def request(iface: str, name: str, sig: str, *args: Any, **options: Any) -> dict:
        handle = "ld" + secrets.token_hex(12)
        sender = bus.get_unique_name()[1:].replace(".", "_")
        path = f"{PATH}/request/{sender}/{handle}"
        replies = []
        subscription = bus.signal_subscribe(
            BUS,
            "org.freedesktop.portal.Request",
            "Response",
            path,
            None,
            0,
            lambda *event: replies.append(event[5].unpack()),
        )
        try:
            options["handle_token"] = variant("s", handle)
            params = variant(f"({sig}a{{sv}})", (*args, options))
            check(call(iface, name, params) == (path,), "Unexpected request handle")
            check(wait(lambda: bool(replies), 60), f"{name} timed out")
            result, data = replies[0]
            check(result == 0, f"{name} denied or cancelled")
            return data
        finally:
            bus.signal_unsubscribe(subscription)
            if not replies:
                with suppress(GLib.Error):
                    call("org.freedesktop.portal.Request", "Close", None, path)

    try:
        paint(0)
        window.fullscreen()
        window.show_all()
        entry.grab_focus()
        entry.connect("changed", lambda field: paint(int(field.get_text() == token)))
        check(wait(window.is_active), "Test window inactive")
        session = request(
            REMOTE,
            "CreateSession",
            "",
            session_handle_token=variant("s", "ld" + secrets.token_hex(12)),
        )["session_handle"]
        request(REMOTE, "SelectDevices", "o", session, types=variant("u", 3))
        request(CAST, "SelectSources", "o", session, types=variant("u", 1))
        data = request(REMOTE, "Start", "os", session, "")
        check(data.get("devices", 0) & 3 == 3, "Need both pointer and keyboard")
        check(len(data.get("streams", [])) == 1, "Need exactly one monitor stream")
        node, props = data["streams"][0]
        check(props.get("source_type", 1) == 1, "Expected monitor")
        size = props.get("size")
        check(size is not None and size == window.get_size()[:], "Unexpected target size")
        result, fds = bus.call_with_unix_fd_list_sync(
            BUS,
            PATH,
            CAST,
            "OpenPipeWireRemote",
            variant("(oa{sv})", (session, {})),
            None,
            0,
            5000,
            None,
            None,
        )
        fd = fds.get(result.unpack()[0])
        pipeline = Gst.parse_launch(
            "pipewiresrc name=source ! videoconvert ! videoscale add-borders=false ! "
            "video/x-raw,format=RGB,width=32,height=32,pixel-aspect-ratio=1/1 ! "
            "appsink name=sink sync=false max-buffers=1 drop=true"
        )
        src = pipeline.get_by_name("source")
        src.set_property("fd", fd)
        if "pipewire-serial" in props:
            src.set_property("target-object", str(props["pipewire-serial"]))
        else:
            src.set_property("path", str(node))
        sink = pipeline.get_by_name("sink")
        pipeline.set_state(Gst.State.PLAYING)

        def matches(index: int) -> bool:
            def sample() -> bool:
                frame = sink.emit("try-pull-sample", 10 * Gst.MSECOND)
                if frame is None:
                    return False
                buf = frame.get_buffer()
                for row, expected in zip((10, 22), colours[index], strict=True):
                    rgb = buf.extract_dup((row * 32 + 16) * 3, 3)
                    if any(abs(a - b) > 12 for a, b in zip(rgb, expected, strict=True)):
                        return False
                return True

            return wait(sample, 8)

        sent = ""

        def send(method: str, sig: str, *args: Any) -> None:
            nonlocal sent
            if method == "PointerMotionAbsolute":
                moves.clear()
            params = variant(f"(oa{{sv}}{sig})", (session, {}, *args))
            call(REMOTE, "Notify" + method, params)
            if method == "PointerButton" and args[-1] == 0:
                check(wait(lambda: bool(clicks)), "Click did not reach the target")
            if method == "KeyboardKeysym" and args[-1] == 0:
                sent += chr(args[0])
                check(wait(lambda: entry.get_text() == sent, 1), "Key not confirmed")

        width = entry.get_allocated_width()
        exercise(
            send,
            matches,
            lambda: window.is_active() and entry.has_focus(),
            lambda: wait(lambda: bool(moves) and abs(moves[-1] - width / 2) < 8),
            lambda: clicks == [1],
            entry.get_text,
            node,
            size,
            token,
        )
    finally:
        if pipeline is not None:
            pipeline.set_state(Gst.State.NULL)
        if fd >= 0:
            os.close(fd)
        if session:
            with suppress(GLib.Error):
                call("org.freedesktop.portal.Session", "Close", None, session)
        window.destroy()


if __name__ == "__main__":
    try:
        run()
    except Exception as error:
        sys.exit(f"Unverified: {error}")
    print("Confirmed click and text via RemoteDesktop, then a new PipeWire frame.")
