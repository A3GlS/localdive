"""Tell whether an action changed the screen."""

from __future__ import annotations

import time
from collections.abc import Callable

import numpy as np
from PIL import ImageChops

from localdive.interfaces import Shot

#: Two captures of the same content differ by less than this per color.
_NOISE = 12
#: Above this many changed pixels it cannot be a caret or a clock.
_LARGE = 5000
#: Sizes in the units the mouse uses. The bars are the places where systems show the time.
_CARET_WIDTH, _CARET_HEIGHT = 3, (8, 80)
_TOP_BAR, _BOTTOM_BAR = 38, 48
_CLOCK_WIDTH, _CLOCK_HEIGHT = 200, 24


def difference(
    before: Shot,
    after: Shot,
    box: tuple[int, int, int, int] | None = None,
) -> float:
    """Return the changed share of the screen, or of box, from 0 to 1.

    A blinking caret never counts, nor does the clock in a menu bar or taskbar when the whole
    screen is compared. So 0 means that nothing happened, and a flipped checkbox is above 0.
    Pass the box of the window to leave out what moves elsewhere, such as a video or the Dock.
    Move the pointer to its place before the first capture: controls light up under it.
    """
    if before.image.size != after.image.size or before.origin != after.origin:
        return 1.0
    first, second = before.image, after.image
    if box is not None:
        left, top, right, bottom = _pixels(box, after)
        if right <= left or bottom <= top:
            return 0.0
        first = first.crop((left, top, right, bottom))
        second = second.crop((left, top, right, bottom))
    changes = ImageChops.difference(first, second)
    edges = changes.getbbox()
    if edges is None:
        return 0.0
    size = changes.width * changes.height
    changed = np.asarray(changes.crop(edges)).max(axis=2) > _NOISE
    count = int(changed.sum())
    if count > _LARGE:
        return count / size
    rows, columns = np.nonzero(changed)
    points = set(zip((columns + edges[0]).tolist(), (rows + edges[1]).tolist(), strict=True))
    count = 0
    for piece in _pieces(points):
        left, right = min(x for x, _ in piece), max(x for x, _ in piece) + 1
        top, bottom = min(y for _, y in piece), max(y for _, y in piece) + 1
        width, height = (right - left) / after.scale, (bottom - top) / after.scale
        low, high = _CARET_HEIGHT
        if width <= _CARET_WIDTH and low <= height <= high:
            continue
        in_bar = (
            bottom <= _TOP_BAR * after.scale
            or top >= after.image.height - _BOTTOM_BAR * after.scale
        )
        if box is None and in_bar and width <= _CLOCK_WIDTH and height <= _CLOCK_HEIGHT:
            continue
        count += len(piece)
    return count / size


def wait_until_still(
    capture: Callable[[], Shot],
    *,
    timeout_s: float = 2.0,
    still_s: float = 0.2,
    check: Callable[[], None] | None = None,
    box: tuple[int, int, int, int] | None = None,
) -> Shot:
    """Capture until the screen, or box, did not change for still_s or the time is up.

    Return the last frame. check runs between captures and may raise to stop.
    """
    deadline = time.monotonic() + timeout_s
    reference = shot = capture()
    since = time.monotonic()
    samples = 0
    while True:
        if check is not None:
            check()
        now = time.monotonic()
        if now >= deadline or samples >= 2 and now - since >= still_s:
            return shot
        time.sleep(min(0.05, still_s))
        shot = capture()
        samples += 1
        if difference(reference, shot, box):
            reference, since = shot, time.monotonic()
            samples = 0


def _pixels(box: tuple[int, int, int, int], shot: Shot) -> tuple[int, int, int, int]:
    """Return left, top, right, bottom of a box in the pixels of the picture."""
    x, y, width, height = box
    left = round(x * shot.scale) - shot.origin[0]
    top = round(y * shot.scale) - shot.origin[1]
    return (
        max(0, left),
        max(0, top),
        max(0, min(shot.image.width, left + round(width * shot.scale))),
        max(0, min(shot.image.height, top + round(height * shot.scale))),
    )


def _pieces(points: set[tuple[int, int]]) -> list[list[tuple[int, int]]]:
    """Split changed pixels into connected pieces. Gaps of one pixel still connect."""
    pieces = []
    while points:
        piece = [points.pop()]
        for x, y in piece:
            near = {(x + dx, y + dy) for dx in range(-2, 3) for dy in range(-2, 3)} & points
            points -= near
            piece.extend(near)
        pieces.append(piece)
    return pieces
