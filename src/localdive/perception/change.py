"""Tell whether an action changed the screen."""

from __future__ import annotations

import math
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


def _measure(
    before: Shot,
    after: Shot,
    box: tuple[int, int, int, int] | None = None,
) -> tuple[float, tuple[int, int, int, int] | None]:
    """Return (changed share 0..1, pixel bounds in after.image), ignoring noise/carets/clocks."""
    if before.image.size != after.image.size or before.origin != after.origin:
        return 1.0, (0, 0, after.image.width, after.image.height)
    first, second = before.image, after.image
    offset_x, offset_y = 0, 0
    if box is not None:
        left, top, right, bottom = _pixels(box, after)
        if right <= left or bottom <= top:
            return 0.0, None
        first = first.crop((left, top, right, bottom))
        second = second.crop((left, top, right, bottom))
        offset_x, offset_y = left, top
    changes = ImageChops.difference(first, second)
    edges = changes.getbbox()
    if edges is None:
        return 0.0, None
    size = changes.width * changes.height
    changed = np.asarray(changes.crop(edges)).max(axis=2) > _NOISE
    count = int(changed.sum())
    if count == 0:
        return 0.0, None
    rows, columns = np.nonzero(changed)
    if count > _LARGE:
        bounds = (
            offset_x + edges[0] + int(columns.min()),
            offset_y + edges[1] + int(rows.min()),
            offset_x + edges[0] + int(columns.max()) + 1,
            offset_y + edges[1] + int(rows.max()) + 1,
        )
        return count / size, bounds
    points = set(zip((columns + edges[0]).tolist(), (rows + edges[1]).tolist(), strict=True))
    count = 0
    min_x, min_y = after.image.width, after.image.height
    max_x, max_y = 0, 0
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
        min_x = min(min_x, offset_x + left)
        min_y = min(min_y, offset_y + top)
        max_x = max(max_x, offset_x + right)
        max_y = max(max_y, offset_y + bottom)
    if count == 0:
        return 0.0, None
    return count / size, (min_x, min_y, max_x, max_y)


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
    return _measure(before, after, box)[0]


def changed_box(
    before: Shot,
    after: Shot,
    box: tuple[int, int, int, int] | None = None,
    *,
    padding: int = 0,
) -> tuple[int, int, int, int] | None:
    """Return the dirty-rect bounding box (x, y, width, height) in desktop mouse units, or None.

    Ignores faint pixel noise, blinking carets, and menu-bar/taskbar clocks just like
    ``difference()``. Optional ``padding`` (in desktop units) expands the region and clamps it to
    the captured screen bounds.
    """
    _, bounds = _measure(before, after, box)
    if bounds is None:
        return None
    pad = max(0, padding)
    img_left, img_top, img_right, img_bottom = bounds
    full_left = math.floor(after.origin[0] / after.scale)
    full_top = math.floor(after.origin[1] / after.scale)
    full_right = math.ceil((after.origin[0] + after.image.width) / after.scale)
    full_bottom = math.ceil((after.origin[1] + after.image.height) / after.scale)
    left = max(full_left, math.floor((img_left + after.origin[0]) / after.scale) - pad)
    top = max(full_top, math.floor((img_top + after.origin[1]) / after.scale) - pad)
    right = min(full_right, math.ceil((img_right + after.origin[0]) / after.scale) + pad)
    bottom = min(full_bottom, math.ceil((img_bottom + after.origin[1]) / after.scale) + pad)
    if right <= left or bottom <= top:
        return None
    return (left, top, right - left, bottom - top)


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
