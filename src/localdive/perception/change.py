"""Tell whether an action changed the screen."""

from __future__ import annotations

from collections.abc import Callable

from localdive.interfaces import Shot


def difference(
    before: Shot,
    after: Shot,
    box: tuple[int, int, int, int] | None = None,
) -> float:
    """Return the changed share of the screen, or of box, from 0 to 1."""
    raise NotImplementedError


def wait_until_still(
    capture: Callable[[], Shot],
    *,
    timeout_s: float = 2.0,
    still_s: float = 0.2,
    check: Callable[[], None] | None = None,
) -> Shot:
    """Capture until two frames in a row match or the time is up. Return the last frame."""
    raise NotImplementedError
