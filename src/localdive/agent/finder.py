"""Look at the desktop and find what a command names.

A control is looked for by its exact name, then by the eyes, then by a close name.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import partial
from typing import Literal

from localdive.a11y.types import Element, ElementSource
from localdive.agent.result import CommandFailed
from localdive.agent.scene import (
    Box,
    Place,
    Scene,
    center,
    changed,
    control_at,
    desktop_box,
    dirty_box,
    distance,
    holds,
    moving_area,
    same_view,
)
from localdive.agent.targets import (
    CONTROLS,
    ROLES,
    Reading,
    clean,
    close,
    exact,
    nearest_names,
    place_of,
    readings,
    sides,
    split_kind,
    window_named,
)
from localdive.events import EventBus
from localdive.grounding.ensemble import EnsembleGrounder
from localdive.grounding.grounder import VLMLocator
from localdive.interfaces import Grounder, ModelError, Screen, Shot
from localdive.perception.change import difference, wait_until_still
from localdive.perception.windows import Window, WindowSource
from localdive.safety.killswitch import KillSwitch

How = Literal["", "accessibility", "eyes", "keyboard", "system"]

_LOOKS = 3
_AGAIN_S = 1.0
_MONITORS = 16
#: The ring of localdive covers a whole monitor and lets every click through. Its bar does not.
_RING_SIZE = 600_000


@dataclass(frozen=True)
class Spot:
    """A control that was found: where it is, what it is called and what found it."""

    place: Place
    name: str
    how: How
    element: Element | None = None

    @property
    def role(self) -> str:
        return self.element.role if self.element else ""

    @property
    def box(self) -> Box | None:
        return self.element.box if self.element else None


class Finder:
    def __init__(
        self,
        screen: Screen,
        elements: ElementSource,
        windows: WindowSource,
        eyes: Grounder,
        *,
        stop: KillSwitch,
        bus: EventBus,
        clear_ring: Callable[[], None],
    ) -> None:
        self.screen = screen
        self.elements = elements
        self.windows = windows
        self.eyes = eyes
        self.stop = stop
        self.bus = bus
        self.clear_ring = clear_ring
        self.capture: Callable[[], Shot] = screen.capture
        self._last_seen: tuple[str, Scene, Spot] | None = None
        self.recent_change: Box | None = None
        self._recent_meta: tuple[int, tuple[int, int], tuple[int, int], int | None] | None = None

    def record_change(self, before: Scene, after: Scene) -> Box | None:
        """Remember a compact dirty region after an action so the next grounding checks it first."""
        dirty = dirty_box(before, after, padding=32)
        if dirty is None:
            self.recent_change = None
            self._recent_meta = None
            return None
        full = desktop_box(after.shot)
        full_area = max(1, full[2] * full[3])
        if dirty[2] < 64 or dirty[3] < 64 or dirty[2] * dirty[3] >= 0.5 * full_area:
            self.recent_change = None
            self._recent_meta = None
            return None
        self.recent_change = dirty
        self._recent_meta = (
            after.shot.monitor,
            after.shot.origin,
            after.shot.image.size,
            after.window.id if after.window else None,
        )
        return dirty

    def _focus_for(self, scene: Scene) -> Box | None:
        if self.recent_change is None or self._recent_meta is None:
            return None
        meta = (
            scene.shot.monitor,
            scene.shot.origin,
            scene.shot.image.size,
            scene.window.id if scene.window else None,
        )
        if meta != self._recent_meta:
            self.recent_change = None
            self._recent_meta = None
            return None
        focus = self.recent_change
        self.recent_change = None
        self._recent_meta = None
        return focus

    # Looking

    def look(self, *, to_act: bool = True) -> Scene:
        """Read the window the user means, and bring it to the front to act in it."""
        self.stop.check()
        self.clear_ring()
        window = self.windows.target()
        if (
            window is not None
            and not window.focused
            and (to_act or self._covered(window))
            and self.windows.activate(window)
        ):
            wait_until_still(self.screen.capture, timeout_s=0.6, still_s=0.1, check=self.stop.check)
            window = self.windows.target() or window
        return self.read(window, self._aim(center(window.box) if window else None))

    def look_at(self, place: Place) -> Scene:
        """Read the window at a place, whatever it is."""
        self.stop.check()
        self.clear_ring()
        return self.read(self.window_at(place), self._aim(place))

    def now(self) -> Scene:
        """The window that is in front at this moment, whatever it is."""
        return self.read(self.windows.target(), self.capture())

    def read(self, window: Window | None, shot: Shot) -> Scene:
        listed = tuple(self.windows.windows())
        if window is not None:
            # The title may be a new one by now.
            window = next((other for other in listed if other.id == window.id), window)
        return Scene(window, listed, self.elements.snapshot(window=window), shot)

    def settle(self, scene: Scene) -> Scene:
        """The scene right before an action: hover colors are there, what moves alone is known.

        This has to be quick. A tooltip that comes up later would look like a change.
        """
        shot = wait_until_still(
            self.capture, timeout_s=0.5, still_s=0.15, check=self.stop.check, box=scene.box
        )
        if difference(scene.shot, shot, scene.box):
            scene = self.read(scene.window, shot)
        moving = None
        for _ in range(4):
            later = self.capture()
            if not difference(shot, later, scene.box):
                break
            moving = moving_area(shot, later, moving)
            time.sleep(0.05)
        return replace(scene, shot=shot, moving=moving)

    def rest(self, seconds: float) -> None:
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            self.stop.check()
            time.sleep(min(0.05, left))

    def window_at(self, place: Place) -> Window | None:
        """The window that a click at this place would hit."""
        for window in self.windows.windows():
            ring = window.own and window.box[2] * window.box[3] > _RING_SIZE
            if not ring and holds(window.box, place):
                return window
        return None

    def _covered(self, window: Window) -> bool:
        """Whether a window of another program lies on top of this one."""
        x, y, width, height = window.box
        for other in self.windows.windows():
            if other.id == window.id:
                return False
            left, top, wide, high = other.box
            apart = left >= x + width or x >= left + wide or top >= y + height or y >= top + high
            if not other.own and not apart:
                return True
        return False

    def _aim(self, place: Place | None) -> Shot:
        """Take this picture and the next ones on the monitor that shows the place."""
        pinned = getattr(self.screen, "pinned_monitor", None)
        if pinned is not None:
            shot = self.screen.capture(pinned)
            self.capture = partial(self.screen.capture, shot.monitor)
            return shot
        shot = self.screen.capture()
        for monitor in range(1, _MONITORS):
            if place is None or holds(desktop_box(shot), place):
                break
            try:
                shot = self.screen.capture(monitor)
            except ValueError:
                break
        self.capture = partial(self.screen.capture, shot.monitor)
        return shot

    # Finding

    def find(self, description: str, scene: Scene, wording: str = "{}") -> tuple[Scene, Spot]:
        """Find one control, with a second look when the screen is still changing.

        wording asks the eyes for the kind of control that is needed. With the bare name they point
        at the label, and a click there does nothing.
        """
        scene, target = self._in_its_window(clean(description), scene)
        if not target.strip():
            raise CommandFailed(
                "No control name was given, so I did not click.",
                "not_found",
                "The action had an empty target.",
                "Name the control to use.",
            )
        for _ in range(_LOOKS):
            spot, elsewhere = self.named(target, scene), ""
            if spot is None:
                try:
                    spot, elsewhere = self.seen(target, scene, wording)
                except ModelError:
                    # Without the eyes a close name is better than nothing.
                    spot = self._similar(target, scene)
                    if spot is None:
                        raise
            spot = spot or self._similar(target, scene)
            if spot is not None:
                return scene, usable(spot)
            self.rest(_AGAIN_S)
            before, scene = scene, self.look()
            if not changed(before, scene):
                break
        raise self.missing(target, scene, elsewhere)

    def named(self, target: str, scene: Scene) -> Spot | None:
        """Find a control by its exact name, in the words of the app or of another language."""
        for reading in readings(target):
            found = innermost(
                [element for element in exact(reading, scene.elements) if element.role in CONTROLS]
            )
            if len(found) == 1:
                return spot_of(found[0])
            if found and reading.name:
                return self._chosen(found, reading, target, scene)
        return None

    def seen(self, target: str, scene: Scene, wording: str = "{}") -> tuple[Spot | None, str]:
        """Ask the eyes. The second value is the title of another window where they saw it."""
        kind = split_kind(readings(target)[0].name)[1]
        question = target if kind else wording.format(target)
        if self._last_seen is not None:
            asked, before, spot = self._last_seen
            # The same question about the same picture has the same answer.
            if asked == question and same_view(before, scene):
                return spot, ""
        focus = self._focus_for(scene)
        if focus is not None and isinstance(self.eyes, (VLMLocator, EnsembleGrounder)):
            point = self.stop.during(
                lambda: self.eyes.locate(scene.shot, question, scene.window, focus=focus)
            )
        else:
            point = self.stop.during(lambda: self.eyes.locate(scene.shot, question, scene.window))
        place = (point.x, point.y)
        top = self.window_at(place) if point.found else None
        if point.found and (top is None or same_app(top, scene.window)):
            controls = tuple(element for element in scene.elements if element.role in CONTROLS)
            element = control_at(place, controls)
            name = element.name if element and element.name else short(target)
            spot = Spot(place, name, "eyes", element)
            self._last_seen = question, scene, spot
            return spot, ""
        self.bus.emit("point", point=replace(point, found=False), target=target, note=point.note)
        return None, title(top) if top and not top.own else ""

    def missing(self, target: str, scene: Scene, elsewhere: str = "") -> CommandFailed:
        name = short(target)
        error = f"I could not find {name} in {title(scene.window)}."
        if elsewhere:
            return CommandFailed(
                error,
                "not_found",
                f"Something like it is in {elsewhere}, which is another window.",
                f'Say "{name} in {elsewhere}" if you mean that one.',
            )
        names = nearest_names(target, scene.elements)
        return CommandFailed(
            error,
            "not_found",
            f"I can see these there: {', '.join(names)}."
            if names
            else "Nothing on the screen looks like it.",
            "Use the name that is on the screen, or open the page with it first.",
        )

    def _in_its_window(self, target: str, scene: Scene) -> tuple[Scene, str]:
        """ "7 on the calculator" is the 7 in that window, so that window has to be in front."""
        for reading in readings(target):
            window = window_named(place_of(reading), scene.windows) if reading.place else None
            if window is None:
                continue
            if scene.window is None or window.id != scene.window.id:
                self.windows.activate(window)
                scene = self.look()
            return scene, target[: target.rindex(reading.place)].strip()
        return scene, target

    def _similar(self, target: str, scene: Scene) -> Spot | None:
        found = innermost(close(target, scene.elements))
        return spot_of(found[0]) if len(found) == 1 else None

    def _chosen(self, found: list[Element], reading: Reading, target: str, scene: Scene) -> Spot:
        """One of several controls with the same name."""
        if reading.ordinal:
            rows = sorted(found, key=lambda e: (round(e.center[1] / 12), e.center[0]))
            index = reading.ordinal - 1 if reading.ordinal > 0 else len(rows) - 1
            if index < len(rows):
                return spot_of(rows[index])
            raise CommandFailed(
                f"There are only {len(rows)} controls named {reading.name}.",
                "not_found",
                f"You asked for number {reading.ordinal}.",
                "Say which one you mean.",
            )
        near = self._near(found, reading, scene)
        if near is not None:
            return spot_of(near)
        if {e.role for e in found} <= {"link"} or {e.role for e in found} <= {"tab"}:
            # Pages repeat a link in the header and the footer. Both lead to the same place.
            return spot_of(found[0])
        if reading.place:
            point = self.stop.during(lambda: self.eyes.locate(scene.shot, target, scene.window))
            closest = min(found, key=lambda e: distance(e.box, (point.x, point.y)))
            if point.found and distance(closest.box, (point.x, point.y)) < 40:
                return spot_of(closest)
        name = found[0].name or short(target)
        raise CommandFailed(
            f"There are {len(found)} controls named {name}, so I did not choose one.",
            "needs_user",
            "The request does not say which one.",
            f'Say it more exactly, for example "the second {name}" or "{name} at the top".',
        )

    def _near(self, found: list[Element], reading: Reading, scene: Scene) -> Element | None:
        """Use the words for the place: a side of the window, or another control beside it."""
        place = place_of(reading)
        if not place or scene.box is None:
            return None
        x, y, width, height = scene.box
        if wanted := sides(place):
            across = {"left": x, "right": x + width}
            down = {"top": y, "bottom": y + height}
            return min(
                found,
                key=lambda e: sum(
                    abs(edges[side] - e.center[axis])
                    for axis, edges in enumerate((across, down))
                    for side in wanted & edges.keys()
                ),
            )
        for anchor in readings(place):
            beside = exact(anchor, scene.elements) if anchor.name else []
            if beside:
                # Things that belong together usually stand in one row.
                ax, ay = beside[0].center
                return min(found, key=lambda e: 3 * abs(e.center[1] - ay) + abs(e.center[0] - ax))
        return None


def spot_of(element: Element) -> Spot:
    return Spot(element.center, element.name, "accessibility", element)


def usable(spot: Spot) -> Spot:
    if spot.element is not None and not spot.element.enabled:
        raise CommandFailed(
            f"{spot.name} is greyed out, so it cannot be used right now.",
            "not_found",
            "The app has switched it off.",
            "Do what the app needs first, then try again.",
        )
    return spot


def innermost(found: list[Element]) -> list[Element]:
    """Leave out a control around another one with the same name, like a row around its link."""
    return [
        outer
        for outer in found
        if not any(inner.id > outer.id and holds(outer.box, inner.center) for inner in found)
    ]


def same_app(window: Window, other: Window | None) -> bool:
    """Whether two windows belong together, like an app and its menu or its dialog."""
    return other is not None and (
        window.id == other.id or (window.pid == other.pid and window.pid > 0)
    )


def title(window: Window | None) -> str:
    return _cut(window.title or window.app) if window else "the window"


def short(target: str) -> str:
    """What the user called a control, without "the" and "button"."""
    whole = readings(target)[0].name
    name, kind = split_kind(whole)
    return _cut(name if name and kind in ROLES else whole)


def _cut(text: str) -> str:
    return text if len(text) <= 60 else f"{text[:57]}..."
