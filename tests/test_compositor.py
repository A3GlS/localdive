from types import SimpleNamespace

import pytest

from localdive.overlay import compositor
from localdive.overlay.compositor import _screen_number, x11_compositor_running


@pytest.mark.parametrize(
    ("display", "screen"),
    [(":0", 0), (":99", 0), (":0.1", 1), ("host.example:10.2", 2), ("", 0), ("nonsense", 0)],
)
def test_screen_number_parses_display(display: str, screen: int) -> None:
    assert _screen_number(display) == screen


def test_compositor_unknown_without_display(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DISPLAY", raising=False)
    assert x11_compositor_running() is None
    assert x11_compositor_running("") is None


class FakeX11:
    """Stand-in for libX11 loaded through ctypes.CDLL."""

    def __init__(self, *, handle=1, atom=2, owner=0) -> None:
        self.calls: list[tuple] = []

        def x_open_display(name):
            self.calls.append(("XOpenDisplay", name))
            return handle

        def x_intern_atom(display, name, only_if_exists):
            self.calls.append(("XInternAtom", display, name, only_if_exists))
            return atom

        def x_get_selection_owner(display, selection):
            self.calls.append(("XGetSelectionOwner", display, selection))
            return owner

        def x_close_display(display):
            self.calls.append(("XCloseDisplay", display))

        self.XOpenDisplay = x_open_display
        self.XInternAtom = x_intern_atom
        self.XGetSelectionOwner = x_get_selection_owner
        self.XCloseDisplay = x_close_display


def _fake_x11(monkeypatch: pytest.MonkeyPatch, fake) -> None:
    monkeypatch.setattr(compositor, "sys", SimpleNamespace(platform="linux"))
    monkeypatch.setattr(compositor.ctypes.util, "find_library", lambda name: "libX11.so.6")
    monkeypatch.setattr(compositor.ctypes, "CDLL", lambda library: fake)


def test_compositor_unknown_without_libx11(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(compositor, "sys", SimpleNamespace(platform="linux"))
    monkeypatch.setattr(compositor.ctypes.util, "find_library", lambda name: None)
    assert x11_compositor_running(":99") is None


def test_compositor_unknown_when_libx11_fails_to_load(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing(library):
        raise OSError("libX11.so.6: cannot open shared object file")

    monkeypatch.setattr(compositor, "sys", SimpleNamespace(platform="linux"))
    monkeypatch.setattr(compositor.ctypes.util, "find_library", lambda name: "libX11.so.6")
    monkeypatch.setattr(compositor.ctypes, "CDLL", missing)
    assert x11_compositor_running(":99") is None


def test_compositor_unknown_when_display_cannot_open(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeX11(handle=0)
    _fake_x11(monkeypatch, fake)
    assert x11_compositor_running(":99") is None
    assert fake.calls == [("XOpenDisplay", b":99")]


def test_compositor_unknown_when_atom_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = FakeX11(atom=0)
    _fake_x11(monkeypatch, fake)
    assert x11_compositor_running(":99.1") is None
    assert ("XInternAtom", 1, b"_NET_WM_CM_S1", False) in fake.calls
    assert fake.calls[-1] == ("XCloseDisplay", 1)


@pytest.mark.parametrize(("owner", "running"), [(0, False), (12345, True)])
def test_compositor_follows_selection_owner(
    monkeypatch: pytest.MonkeyPatch, owner: int, running: bool
) -> None:
    fake = FakeX11(owner=owner)
    _fake_x11(monkeypatch, fake)
    assert x11_compositor_running(":99") is running
    assert ("XGetSelectionOwner", 1, 2) in fake.calls
    assert fake.calls[-1] == ("XCloseDisplay", 1)
