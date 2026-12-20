"""A small desktop in memory: windows with controls that can be seen, read, clicked and typed into.

It behaves like a real one where it matters: a click goes to whatever lies on top, keys go to the
window with the focus, and the picture shows the state of every control.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any

from PIL import Image, ImageDraw

from localdive.a11y.types import Element, Snapshot
from localdive.interfaces import Point, Shot
from localdive.perception.windows import Window

Box = tuple[int, int, int, int]


@dataclass
class Control:
    """box is inside the window. act runs on a click, alternate on a right or a double click."""

    role: str
    name: str
    box: Box
    act: Callable[[], None] | None = None
    alternate: Callable[[], None] | None = None
    value: str | None = None
    enabled: bool = True
    checked: bool | None = None
    selected: bool | None = None
    visible: bool = True
    closes_window: bool = False


@dataclass
class Pane:
    """One window and everything in it."""

    id: int
    title: str
    box: Box = (50, 40, 500, 400)
    app: str = ""
    pid: int = 0
    controls: list[Control] = field(default_factory=list)
    focused: Control | None = None
    own: bool = False
    launcher: bool = False
    elevated: bool = False  # Runs as administrator: input from localdive has no effect.
    typed: str = ""
    keys: list[tuple[str, ...]] = field(default_factory=list)
    on_key: Callable[[tuple[str, ...]], None] | None = None

    def button(
        self,
        name: str,
        act: Callable[[], None] | None = None,
        role: str = "button",
        *,
        closes_window: bool = False,
    ) -> Any:
        row = len(self.controls)
        control = Control(
            role,
            name,
            (20 + 160 * (row % 3), 30 + 50 * (row // 3), 140, 36),
            act,
            closes_window=closes_window,
        )
        self.controls.append(control)
        return control


class Clock:
    """Time that only passes when somebody sleeps or looks at it."""

    def __init__(self, patch: Any) -> None:
        self.now = 1000.0
        self.later: list[tuple[float, Callable[[], None]]] = []
        patch.setattr(time, "monotonic", self.monotonic)
        patch.setattr(time, "sleep", self.sleep)

    def monotonic(self) -> float:
        self.sleep(0.0005)
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds
        due = [job for job in self.later if job[0] <= self.now]
        self.later = [job for job in self.later if job[0] > self.now]
        for _, act in due:
            act()

    def after(self, seconds: float, act: Callable[[], None]) -> None:
        self.later.append((self.now + seconds, act))


class Desktop:
    """The screen, the windows, the accessibility tree, the eyes and the hands in one object."""

    platform = "linux"

    def __init__(self, *panes: Pane, tree: bool = True) -> None:
        self.panes = list(panes)  # front to back
        self.active = next((p for p in self.panes if not p.own and not p.launcher), None)
        self.tree = tree
        self.events: list[tuple[Any, ...]] = []
        self.looks: list[str] = []
        self.pointer = (0, 0)
        self.sees: dict[str, Any] = {}
        self.stubborn: set[int] = set()
        self.ring: Point | None = None
        self.glides: list[tuple[int, int]] = []
        self.menu: Pane | None = None  # lies on top, and no system lists it as a window

    # Windows

    def windows(self) -> list[Window]:
        return [
            Window(
                p.id,
                p.title,
                p.app,
                p.pid or p.id,
                p.box,
                p is self.active,
                p.own,
                p.launcher,
                p.elevated,
            )
            for p in self.panes
        ]

    def target(self) -> Window | None:
        found = [w for w in self.windows() if not w.own and not w.launcher]
        return next((w for w in found if w.focused), found[0] if found else None)

    def activate(self, window: Window) -> bool:
        self.events.append(("activate", window.title))
        self.menu = None
        pane = self.pane(window.id)
        if pane is None or pane.id in self.stubborn:
            return False
        self.raise_(pane)
        return True

    def close(self, window: Window) -> bool:
        self.events.append(("close", window.title))
        pane = self.pane(window.id)
        if pane is None or pane.id in self.stubborn:
            return False
        self.remove(pane)
        return True

    def minimize(self, window: Window) -> bool:
        self.events.append(("minimize", window.title))
        pane = self.pane(window.id)
        if pane is None or pane.id in self.stubborn:
            return False
        self.remove(pane)
        return True

    def pane(self, number: int) -> Pane | None:
        return next((p for p in self.panes if p.id == number), None)

    def raise_(self, pane: Pane) -> None:
        self.panes.remove(pane)
        self.panes.insert(0, pane)
        self.active = pane

    def add(self, pane: Pane) -> None:
        self.panes.insert(0, pane)
        self.active = pane

    def remove(self, pane: Pane) -> None:
        self.panes.remove(pane)
        if self.active is pane:
            self.active = next((p for p in self.panes if not p.own and not p.launcher), None)

    # Accessibility

    def snapshot(
        self, max_elements: int = 200, timeout_s: float = 1.5, window: Window | None = None
    ) -> Snapshot:
        pane = self.pane(window.id) if window else self.active
        if not self.tree or pane is None:
            return Snapshot("", "", (), "none", "there is no accessibility here")
        found = self._elements(pane, 0)
        if self.menu is not None and pane is self.active:
            found += self._elements(self.menu, len(found))
        return Snapshot(pane.app, pane.title, tuple(found), "fake")

    def _elements(self, pane: Pane, first: int) -> list[Element]:
        return [
            Element(
                id=number,
                role=c.role,
                name=c.name,
                value=c.value,
                box=(pane.box[0] + c.box[0], pane.box[1] + c.box[1], c.box[2], c.box[3]),
                enabled=c.enabled,
                focused=c is pane.focused and pane is self.active,
                checked=c.checked,
                selected=c.selected,
                closes_window=c.closes_window,
            )
            for number, c in enumerate(pane.controls, first)
            if c.visible
        ]

    # Screen

    def capture(self, monitor: int | None = None) -> Shot:
        if monitor not in (None, 1):
            raise ValueError("Monitor must be between 1 and 1")
        image = Image.new("RGB", (800, 600), "#204060")
        draw = ImageDraw.Draw(image)
        for pane in reversed(self._stack()):
            x, y, width, height = pane.box
            draw.rectangle((x, y, x + width, y + height), "white", "black")
            draw.text((x + 6, y + 6), pane.title, "black")
            for c in pane.controls:
                if not c.visible:
                    continue
                left, top = x + c.box[0], y + c.box[1]
                edge = (left, top, left + c.box[2], top + c.box[3])
                on = c.checked or c.selected
                draw.rectangle(edge, "#80c080" if on else "#e0e0e0", "black")
                draw.text((left + 4, top + 4), f"{c.name} {c.value or ''}", "black")
            draw.text((x + 6, y + height - 16), pane.typed[-60:], "black")
        if self.ring is not None:
            x, y = self.ring.x, self.ring.y
            draw.ellipse((x - 30, y - 30, x + 30, y + 30), outline="orange", width=6)
        return Shot(image, 1, (0, 0), 1.0)

    # Eyes: they read the names like a person, sees holds what they get wrong

    def locate(self, shot: Shot, target: str, window: Window | None = None) -> Point:
        self.looks.append(target)
        if target in self.sees:
            answer = self.sees[target]
            if isinstance(answer, Exception):
                raise answer
            return Point(*answer) if answer else Point(0, 0, found=False)
        words = target.casefold()
        for pane in self._stack():
            for c in pane.controls:
                if c.visible and c.name and c.name.casefold() in words:
                    x, y = pane.box[0] + c.box[0], pane.box[1] + c.box[1]
                    return Point(x + c.box[2] // 2, y + c.box[3] // 2)
        return Point(0, 0, found=False)

    # Hands

    def move(self, x: int, y: int, glide: float | None = None) -> None:
        self.pointer = (x, y)

    def click(self, x: int, y: int, button: str = "left", double: bool = False) -> None:
        self.pointer = (x, y)
        pane, control = self._under(x, y)
        kind = "double" if double else button
        self.events.append((kind, control.name if control else pane.title if pane else None))
        in_menu, self.menu = pane is self.menu, None
        if pane is None or pane.elevated:
            return
        if not in_menu:
            self.raise_(pane)
        if control is None or not control.enabled:
            return
        if control.role in {"textbox", "combobox", "slider"}:
            pane.focused = control
        act = control.act if kind == "left" else control.alternate
        if act is not None:
            act()

    def _stack(self) -> list[Pane]:
        return [*([self.menu] if self.menu else []), *self.panes]

    def _under(self, x: int, y: int) -> tuple[Pane | None, Control | None]:
        for pane in self._stack():
            left, top, width, height = pane.box
            if not (left <= x < left + width and top <= y < top + height):
                continue
            for c in reversed(pane.controls):
                a, b = x - left - c.box[0], y - top - c.box[1]
                if c.visible and 0 <= a < c.box[2] and 0 <= b < c.box[3]:
                    return pane, c
            return pane, None
        return None, None

    def drag(self, start: tuple[int, int], end: tuple[int, int]) -> None:
        first, last = self._under(*start)[1], self._under(*end)[1]
        self.events.append(("drag", first and first.name, last and last.name))
        if first is not None and last is not None and first.act is not None:
            first.box = last.box

    def type_text(self, text: str) -> None:
        self.events.append(("type", text))
        pane = self.active
        if pane is None or pane.elevated:
            return
        if pane.focused is not None:
            pane.focused.value = (pane.focused.value or "") + text
        else:
            pane.typed += text

    def press_keys(self, keys: list[str]) -> None:
        self.events.append(("keys", *keys))
        pane = self.active
        if pane is None or pane.elevated:
            return
        pane.keys.append(tuple(keys))
        if keys == ["mod", "a"] and pane.focused is not None:
            pane.focused.value = ""
        if pane.on_key is not None:
            pane.on_key(tuple(keys))

    def scroll(
        self, direction: str, amount: int = 5, x: int | None = None, y: int | None = None
    ) -> None:
        self.events.append(("scroll", direction, amount))

    # Overlay

    def show_point(self, point: Point, label: str = "") -> None:
        self.ring = replace(point)

    def glide_to(self, point: Point) -> None:
        self.glides.append((point.x, point.y))

    def clear(self) -> None:
        self.ring = None

    # What the tests ask

    def presses(self, name: str) -> int:
        """How many clicks of any kind hit the control."""
        return sum(event == ("left", name) for event in self.events)

    def input(self) -> list[tuple[Any, ...]]:
        """Everything that was sent to the desktop, without window changes."""
        return [event for event in self.events if event[0] != "activate"]
