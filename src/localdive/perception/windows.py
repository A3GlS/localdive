"""Desktop windows, front to back."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Window:
    """One visible window. box is x, y, width, height in the units the mouse uses."""

    id: int
    title: str = ""
    app: str = ""
    pid: int = 0
    box: tuple[int, int, int, int] = (0, 0, 0, 0)
    focused: bool = False
    own: bool = False
    launcher: bool = False


class WindowSource(Protocol):
    def windows(self) -> list[Window]:
        """Return the visible windows, front to back."""
        ...

    def target(self) -> Window | None:
        """Return the front window the user means.

        Windows of localdive and the terminal that started it are skipped.
        """
        ...

    def activate(self, window: Window) -> bool:
        """Bring a window to the front and report whether it got there."""
        ...


def make_windows() -> WindowSource:
    """Create the window source for this platform."""
    raise NotImplementedError
