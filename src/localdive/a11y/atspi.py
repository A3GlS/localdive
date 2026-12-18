"""Linux accessibility elements, read from AT-SPI over D-Bus.

The usual client library comes in system packages that an isolated install cannot see, so this
talks to the accessibility bus itself. Every control is read by a small task of its own and all
questions are under way at the same time, which makes a window cost a few round trips.
"""

from __future__ import annotations

import math
import os
import time
from collections import deque
from collections.abc import Callable, Generator, Iterator
from dataclasses import dataclass
from threading import Lock
from typing import Any

from jeepney import DBusAddress, HeaderFields, Message, MessageType, new_method_call
from jeepney.io.blocking import open_dbus_connection

from localdive.a11y.base import (
    ANYWHERE,
    ATSPI_ROLES,
    Box,
    Node,
    TreeSource,
    clean_name,
    clip,
    flatten,
    is_title_bar_role,
    normalize_role,
)
from localdive.a11y.types import Element
from localdive.perception.windows import Window

_ACCESSIBLE = "org.a11y.atspi.Accessible"
_COMPONENT = "org.a11y.atspi.Component"
_TEXT = "org.a11y.atspi.Text"
_SCREEN, _WINDOW = 0, 1
_LABELLED_BY = 2

# Numbers of AtspiStateType.
_ACTIVE, _CHECKED, _EDITABLE, _ENABLED, _EXPANDABLE, _EXPANDED = 1, 4, 7, 8, 9, 10
_FOCUSABLE, _FOCUSED, _PRESSED, _SELECTABLE, _SELECTED = 11, 12, 20, 22, 23
_SENSITIVE, _SHOWING, _VISIBLE, _INDETERMINATE = 24, 25, 30, 32
_CHECKABLE, _HAS_POPUP = 41, 42

_FIELDS = {"textbox", "combobox", "slider"}
_CHECKED_ROLES = {"checkbox", "radio", "switch"}
_SELECTED_ROLES = {"tab", "listitem", "treeitem"}
#: Menus and lists that are open in a window of their own.
_POPUPS = {"window", "popup menu", "menu"}
_PAGES = {"document web", "document frame"}
#: A list with more rows than this is read only where it can be seen.
_MANY = 3000
#: Time for what is out of sight.
_HIDDEN_S = 0.3
_LONGEST_TEXT = 1000

#: A task yields questions and is continued with the answers, None for each that failed.
_Task = Generator[list[Message], Any, None]


@dataclass(eq=False)
class _Object(Node):
    """One accessible object: its address on the bus and what it answered."""

    bus: str = ""
    path: str = ""
    states: int = 0
    kind: str = ""
    role: str = "other"
    name: str = ""
    description: str = ""
    value: str | None = None
    box: Box = (0, 0, 0, 0)

    def ask(
        self, method: str, signature: str | None = None, *body: Any, of: str = _ACCESSIBLE
    ) -> Message:
        return new_method_call(DBusAddress(self.path, self.bus, of), method, signature, body)

    def get(self, name: str, of: str = _ACCESSIBLE) -> Message:
        return self.ask("Get", "ss", of, name, of="org.freedesktop.DBus.Properties")

    def extents(self, coordinates: int) -> Message:
        return self.ask("GetExtents", "u", coordinates, of=_COMPONENT)

    def has(self, *states: int) -> bool:
        return any(self.states >> state & 1 for state in states)

    def finish(self, place: Callable[[Box], Box]) -> None:
        """Put the answers together, with all places in the units of the mouse."""
        checkable = self.role in _CHECKED_ROLES or self.has(_CHECKABLE)
        checkable = checkable or self.kind == "toggle button"
        self.element = Element(
            id=0,
            role=self.role,
            name=self.name,
            value=self.value,
            box=place(self.box),
            enabled=self.has(_ENABLED, _SENSITIVE),
            focused=self.has(_FOCUSED),
            checked=self.has(_CHECKED, _PRESSED)
            if checkable and not self.has(_INDETERMINATE)
            else None,
            selected=self.has(_SELECTED) if self.role in _SELECTED_ROLES else None,
            expanded=self.has(_EXPANDED) if self.has(_EXPANDABLE) else None,
            description=self.description,
            visible=self.has(_SHOWING),
        )
        self.area = place(self.area)
        self.piece = self.kind == "static"
        for child in self.children:
            child.finish(place)


@dataclass
class _Round:
    """The questions a task waits for."""

    task: _Task
    answers: list[Any]
    open: int


class _Bus:
    """A D-Bus connection on which many small tasks run at the same time."""

    def __init__(self, address: str, clock: Callable[[], float]) -> None:
        self._connection = open_dbus_connection(address)
        self._clock = clock
        self._ready: deque[tuple[_Task, list[Any] | None]] = deque()
        #: Set when an answer did not come in time during the last look.
        self.late = False

    def start(self, task: _Task) -> None:
        self._ready.append((task, None))

    def ask(self, questions: list[Message], deadline: float) -> list[Any]:
        """Return the answers, None for each that failed or came too late."""
        answers: list[Any] = [None] * len(questions)

        def task() -> _Task:
            answers[:] = yield questions

        self.start(task())
        self.run(deadline)
        return answers

    def run(self, deadline: float) -> bool:
        """Run all tasks to their end. Return False when the time was over before."""
        waiting: dict[int, tuple[_Round, int, bool]] = {}
        while True:
            self._connection.sock.sendall(b"".join(self._continue(waiting)))
            if not waiting:
                return True
            left = deadline - self._clock()
            if left <= 0:
                self.late = True
                return False
            try:
                reply = self._connection.receive(timeout=left)
            except TimeoutError:
                self.late = True
                return False
            # Signals and answers to an older look that ran out of time are nobody's.
            found = waiting.pop(reply.header.fields.get(HeaderFields.reply_serial, 0), None)
            if found is None:
                continue
            round_, index, is_property = found
            if reply.header.message_type is MessageType.method_return and reply.body:
                round_.answers[index] = reply.body[0][1] if is_property else reply.body[0]
            round_.open -= 1
            if not round_.open:
                self._ready.append((round_.task, round_.answers))

    def _continue(self, waiting: dict[int, tuple[_Round, int, bool]]) -> Iterator[bytes]:
        while self._ready:
            task, answers = self._ready.popleft()
            try:
                questions = task.send(answers)
            except StopIteration:
                continue
            if not questions:
                self._ready.append((task, []))
                continue
            round_ = _Round(task, [None] * len(questions), len(questions))
            for index, question in enumerate(questions):
                serial = next(self._connection.outgoing_serial)
                is_property = question.header.fields[HeaderFields.member] == "Get"
                waiting[serial] = round_, index, is_property
                yield question.serialise(serial)


class _Look:
    """One look at a window and at the menus it has open."""

    def __init__(self, bus: _Bus, clock: Callable[[], float], deadline: float) -> None:
        self._bus, self._clock, self._deadline = bus, clock, deadline
        self._seconds = f"{max(0.0, deadline - clock()):.1f}"
        self._coordinates = _SCREEN
        self._registry: list[_Object] | None = []
        #: Whether the app was found on the bus by its process number or by its title.
        self._found = False
        self._hidden: list[tuple[int, _Object, Box]] = []
        self._empty: list[tuple[_Object, Box]] = []

    def read(self, window: Window, client: Box) -> tuple[list[Element], str]:
        self._bus.late = False
        roots = self._roots(window)
        if not roots:
            return [], self._why(window)
        place = self._places(roots[0], window, client)
        for root in roots:
            self._bus.start(self._visit(root, ANYWHERE))
        complete = self._bus.run(self._deadline)
        while self._empty and self._clock() < self._deadline:
            # A browser starts to describe its page when somebody asks for the first time.
            time.sleep(0.1)
            pages, self._empty = self._empty, []
            for node, area in pages:
                self._bus.start(self._visit(node, area))
            complete = self._bus.run(self._deadline) and complete
        self._read_hidden()
        for root in roots:
            root.finish(place)
        # A menu that is open lies on top, so it comes first.
        found = [element for root in (*roots[1:], roots[0]) for element in flatten(root)]
        if self._empty:
            return found, "the page shows no controls yet"
        return found, "" if complete else "the app answered slowly, some controls are missing"

    def _why(self, window: Window) -> str:
        """Say why nothing could be read, and what to do."""
        if self._registry is None:
            return (
                f"The accessibility service of the desktop did not answer in {self._seconds} "
                "seconds. Log out and in again, then try once more."
            )
        if self._found and self._bus.late:
            return (
                f"{window.app or 'This app'} did not answer in {self._seconds} seconds. "
                "It may be busy; look again when it responds."
            )
        return (
            "This app does not show its controls to the accessibility service. Apps that "
            "were open before localdive may do so after a restart."
        )

    def _read_hidden(self) -> None:
        """Read what has to be scrolled into view, nearest first, as far as a moment allows."""
        self._hidden.sort(key=lambda found: found[0])
        deadline = min(self._deadline, self._clock() + _HIDDEN_S)
        for start in range(0, len(self._hidden), 50):
            for _, node, area in self._hidden[start : start + 50]:
                self._bus.start(self._visit(node, area, hidden=True))
            if not self._bus.run(deadline):
                break

    def _roots(self, window: Window) -> list[_Object]:
        """Return the window, then the menus and lists that are open in windows of their own."""
        registry = _Object(bus="org.a11y.atspi.Registry", path="/org/a11y/atspi/accessible/root")
        daemon = _Object(bus="org.freedesktop.DBus", path="/org/freedesktop/DBus")
        apps = self._children([registry], self._deadline)
        if apps is None:
            self._registry = None
            return []
        pids = self._bus.ask(
            [
                daemon.ask("GetConnectionUnixProcessID", "s", app.bus, of="org.freedesktop.DBus")
                for app in apps
            ],
            self._deadline,
        )
        title = clean_name(window.title)
        own = [app for app, pid in zip(apps, pids, strict=True) if pid == window.pid]
        if own:
            self._found = True
            tops = self._tops(own, self._deadline)
        else:
            # A sandbox hides the process number, then the title tells. An app that hangs
            # must not use up the time of the others.
            for app in apps:
                self._bus.late = False
                tops = self._tops([app], min(self._deadline, self._clock() + 0.2))
                if title and any(top.name == title for top in tops):
                    self._found = True
                    break
            else:
                return []
        popups = [top for top in tops if top.kind in _POPUPS]
        windows = [top for top in tops if top.kind not in _POPUPS]
        windows.sort(
            key=lambda top: (
                top.name != title,
                math.dist(top.box, window.box),
                not top.has(_ACTIVE),
            )
        )
        return windows[:1] + popups if windows else []

    def _children(self, nodes: list[_Object], deadline: float) -> list[_Object] | None:
        lists = self._bus.ask([node.ask("GetChildren") for node in nodes], deadline)
        if not any(found is not None for found in lists):
            return None
        return _objects([address for found in lists for address in found or ()])

    def _tops(self, apps: list[_Object], deadline: float) -> list[_Object]:
        """Return the windows of the apps that are on the screen."""
        tops = self._children(apps, deadline) or []
        questions = [
            question
            for top in tops
            for question in (
                top.ask("GetState"),
                top.ask("GetRoleName"),
                top.get("Name"),
                top.extents(_SCREEN),
                # Chromium builds its tree when somebody asks for this.
                top.ask("GetAttributes"),
            )
        ]
        answers = self._bus.ask(questions, deadline)
        for index, top in enumerate(tops):
            states, kind, name, box, _ = answers[5 * index : 5 * index + 5]
            top.states, top.kind, top.name = _bits(states), kind or "", clean_name(name)
            top.box = box or top.box
        return [top for top in tops if top.has(_SHOWING)]

    def _places(self, main: _Object, window: Window, client: Box) -> Callable[[Box], Box]:
        """Find out how the app counts: most in pixels, some in larger units or from the window."""
        [inside] = self._bus.ask([main.extents(_WINDOW)], self._deadline)
        left, top = 0, 0
        origin = window.box
        if main.box[:2] == (0, 0):
            # GTK 4 does not know where its window is and calls every place on the screen 0, 0.
            self._coordinates = _WINDOW
        elif inside:
            left, top = main.box[0] - inside[0], main.box[1] - inside[1]
            origin = client
        scale = origin[2] / main.box[2] if main.box[2] else 1.0
        quarters = round(scale * 4) / 4
        # The window may count its title bar and border, which the client area leaves out.
        scale = quarters if quarters and abs(scale / quarters - 1) < 0.03 else scale
        if scale == 1 and self._coordinates == _SCREEN:
            return lambda box: box
        return lambda box: (
            round(origin[0] + scale * (box[0] - left)),
            round(origin[1] + scale * (box[1] - top)),
            round(scale * box[2]),
            round(scale * box[3]),
        )

    def _visit(
        self,
        node: _Object,
        area: Box,
        *,
        page: bool = False,
        popup: bool = False,
        hidden: bool = False,
        title_bar: bool = False,
    ) -> _Task:
        """Read one object and start a task for each child. area is where it can be seen."""
        if not node.states:
            yield from _states([node])
        kind, box, count = yield [
            node.ask("GetRoleName"),
            node.extents(self._coordinates),
            node.get("ChildCount"),
        ]
        node.kind, node.box, node.area = kind or "", box or node.box, area
        node.in_title_bar = title_bar
        if hidden and (min(node.box) < ANYWHERE[0] or clip(node.box, area) == node.box):
            # Closed menus have no place, and what is in sight but not shown is on another page.
            return
        role = normalize_role(kind, ATSPI_ROLES)
        if role == "listitem" and not node.has(_SELECTABLE, _FOCUSABLE):
            # Pages and toolbars are full of cells and pictures that cannot be used.
            role = "other"
        if self._coordinates == _WINDOW and (kind == "menu" or popup and role == "other"):
            # GTK 4 gives wrong places for what is open in a popup.
            return
        node.role = role
        if role == "other" and min(node.box[2:]) > 0 and (not page or kind == "scroll pane"):
            # On a web page a part may lie outside the one it belongs to.
            area = clip(node.box, area)
        elif role in {"menuitem", "combobox"} or node.has(_HAS_POPUP):
            area = ANYWHERE
        if kind in _PAGES and not page:
            page = True
            if count == 0:
                self._empty.append((node, node.area))
        if count is None or count > 0:
            if (count or 0) > _MANY:
                addresses = yield from self._seen_rows(node, area)
            else:
                [addresses] = yield [node.ask("GetChildren")]
            node.children = _objects(addresses)
            yield from _states(node.children)
            shown = [index for index, child in enumerate(node.children) if child.has(_SHOWING)]
            child_title_bar = title_bar or is_title_bar_role(kind)
            for index, child in enumerate(node.children):
                if child.has(_SHOWING) or hidden:
                    popups = node.has(_HAS_POPUP)
                    self._bus.start(
                        self._visit(
                            child,
                            area,
                            page=page,
                            popup=popups,
                            hidden=hidden,
                            title_bar=child_title_bar,
                        )
                    )
                elif child.has(_VISIBLE):
                    far = min((abs(index - other) for other in shown), default=index)
                    self._hidden.append((far, child, area))
        if role != "other" or node.has(_FOCUSED):
            yield from _describe(node)
        elif page:
            # Text between other things belongs to the part of the page it stands in.
            text = yield from _text(node)
            node.name = clean_name((text or "").replace("\ufffc", " "))
            node.role = "text" if node.name else "other"

    def _seen_rows(
        self, node: _Object, area: Box
    ) -> Generator[list[Message], Any, list[tuple[str, str]]]:
        """Return the rows of a very long list that are on the screen."""
        x, y, width, height = clip(node.box, area)
        points = [
            (x + width * part // 6, y + down) for part in (1, 3, 5) for down in range(6, height, 12)
        ]
        if not points:
            return []
        found = yield [
            node.ask("GetAccessibleAtPoint", "iiu", *point, self._coordinates, of=_COMPONENT)
            for point in points
        ]
        rows = dict.fromkeys(address for address in found if address)
        return [
            address for address in rows if address[1] not in (node.path, "/org/a11y/atspi/null")
        ]


def _objects(addresses: list[tuple[str, str]] | None) -> list[_Object]:
    return [_Object(bus=bus, path=path) for bus, path in addresses or ()]


def _states(nodes: list[_Object]) -> _Task:
    answers = yield [node.ask("GetState") for node in nodes]
    for node, states in zip(nodes, answers, strict=True):
        node.states = _bits(states)


def _text(node: _Object) -> Generator[list[Message], Any, str | None]:
    """Return the text of a field or a part of a page. Firefox wants to be asked for no more."""
    [length] = yield [node.get("CharacterCount", _TEXT)]
    if not length:
        return None if length is None else ""
    [text] = yield [node.ask("GetText", "ii", 0, min(length, _LONGEST_TEXT), of=_TEXT)]
    return None if text is None else str(text)


def _describe(node: _Object) -> _Task:
    """Ask for the name, the value and what the control says about itself."""
    name, description = yield [node.get("Name"), node.get("Description")]
    node.name, node.description = clean_name(name), clean_name(description)
    if node.role == "combobox" and not node.has(_EDITABLE):
        # The name of a list is the row it shows, its label stands beside it.
        node.value, node.name = node.name or None, ""
    elif node.role in {"textbox", "combobox"} and node.kind != "password text":
        node.value = yield from _text(node)
    elif node.role == "slider":
        [number] = yield [node.get("CurrentValue", "org.a11y.atspi.Value")]
        node.value = None if number is None else f"{number:g}"
    if node.role in _FIELDS and not node.name:
        relations, attributes = yield [node.ask("GetRelationSet"), node.ask("GetAttributes")]
        targets = [t for kind, found in relations or () if kind == _LABELLED_BY for t in found]
        labels = yield [target.get("Name") for target in _objects(targets)]
        label = clean_name(" ".join(filter(None, labels))).rstrip(" :*")
        hints = attributes or {}
        hint = hints.get("placeholder-text") or hints.get("placeholder")
        node.name = label or clean_name(hint) or node.description


def _bits(states: list[int] | None) -> int:
    return sum(part << 32 * index for index, part in enumerate(states or ()))


class AtspiSource(TreeSource):
    """Read a window and its open menus."""

    name = "atspi"

    def __init__(self, windows: Any = None, *, clock: Callable[[], float] = time.monotonic) -> None:
        super().__init__(windows, clock=clock)
        self._lock = Lock()
        self._bus: _Bus | None = None

    def read(self, window: Window, deadline: float) -> tuple[list[Element], str]:
        with self._lock:
            try:
                self._bus = self._bus or _Bus(_bus_address(), self._clock)
                look = _Look(self._bus, self._clock, deadline)
                return look.read(window, self._windows.client_box(window))
            except Exception:
                # The service may have been started again. The next look connects anew.
                self._bus = None
                raise


def _bus_address() -> str:
    """Switch accessibility on, as a screen reader does, and return the address of its bus."""
    folder = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    session = os.environ.get("DBUS_SESSION_BUS_ADDRESS") or f"unix:path={folder}/bus"
    service = DBusAddress("/org/a11y/bus", "org.a11y.Bus", "org.a11y.Bus")
    with open_dbus_connection(session) as connection:
        switch = new_method_call(
            service.with_interface("org.freedesktop.DBus.Properties"),
            "Set",
            "ssv",
            ("org.a11y.Status", "IsEnabled", ("b", True)),
        )
        connection.send_and_get_reply(switch, timeout=2)
        reply = connection.send_and_get_reply(new_method_call(service, "GetAddress"), timeout=2)
    if reply.header.message_type is not MessageType.method_return:
        raise RuntimeError(
            "this desktop has no accessibility service. Install the package at-spi2-core and log "
            "in again"
        )
    return str(reply.body[0])
