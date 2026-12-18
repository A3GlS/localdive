"""The Linux reader, answered by a fake accessibility bus."""

from __future__ import annotations

import itertools
import os
from collections import deque
from types import SimpleNamespace
from typing import Any

import pytest
from jeepney import HeaderFields, Parser, new_error, new_method_return

from localdive.a11y import atspi
from localdive.a11y.types import Snapshot
from localdive.perception.windows import Window

ROOT = "/org/a11y/atspi/accessible/root"
REGISTRY = "org.a11y.atspi.Registry"
DAEMON = "org.freedesktop.DBus"
ACCESSIBLE = "org.a11y.atspi.Accessible"
PROPERTIES = "org.freedesktop.DBus.Properties"
COMPONENT = "org.a11y.atspi.Component"
TEXT = "org.a11y.atspi.Text"
WINDOW = Window(11, " Files ", "pcmanfm", 4242, (100, 100, 800, 600), focused=True)


def states(*names: str) -> int:
    return sum(1 << getattr(atspi, f"_{name.upper()}") for name in names)


SHOWN = ("enabled", "sensitive", "showing", "visible")


class Item:
    """One accessible object of the fake bus."""

    def __init__(
        self,
        path: str,
        role: str = "",
        name: str = "",
        *,
        state: int = 0,
        box: tuple[int, int, int, int] = (0, 0, 0, 0),
        inside: tuple[int, int, int, int] | None = None,
        text: str | None = None,
        value: float | None = None,
        description: str = "",
        attributes: dict[str, str] | None = None,
        labels: list[str] | None = None,
    ) -> None:
        self.path, self.role, self.name = path, role, name
        self.state, self.box, self.inside = state, box, inside
        self.text, self.value, self.description = text, value, description
        self.attributes, self.labels = attributes or {}, labels or []
        self.children: list[Item] = []
        #: A hung app answers nothing at all.
        self.hangs = False
        self.empty_first_time = False


def tree(bus: str = ":1.7", pid: int = 4242) -> Item:
    """An app with a window: a label, a check box, two fields, a list, a slider and a menu bar."""
    app = Item(ROOT, "application", "pcmanfm", state=states(*SHOWN), box=(100, 100, 800, 600))
    app.bus, app.pid = bus, pid
    frame = Item(
        f"{ROOT}/frame",
        "frame",
        " Files ",
        state=states("active", *SHOWN),
        box=(100, 100, 800, 600),
        inside=(100, 100, 800, 600),
    )
    app.children = [frame]
    label = Item(
        f"{ROOT}/frame/1", "label", "Dark mode", state=states(*SHOWN), box=(150, 150, 90, 24)
    )
    check = Item(
        f"{ROOT}/frame/2",
        "check box",
        "Dark mode",
        state=states("checkable", "checked", *SHOWN),
        box=(150, 180, 20, 20),
    )
    search = Item(
        f"{ROOT}/frame/3",
        "entry",
        "Search",
        state=states("editable", "focused", *SHOWN),
        box=(150, 220, 200, 26),
        text="hello",
    )
    user = Item(
        f"{ROOT}/frame/4",
        "entry",
        "",
        state=states("editable", *SHOWN),
        box=(150, 260, 200, 26),
        text="",
        labels=[f"{ROOT}/frame/5"],
    )
    user_label = Item(
        f"{ROOT}/frame/5", "label", "User name :", state=states(*SHOWN), box=(60, 260, 80, 26)
    )
    password = Item(
        f"{ROOT}/frame/6",
        "password text",
        "Password",
        state=states("editable", *SHOWN),
        box=(150, 300, 200, 26),
        text="secret",
    )
    size = Item(
        f"{ROOT}/frame/7", "combo box", "Large", state=states(*SHOWN), box=(150, 340, 120, 26)
    )
    sync = Item(
        f"{ROOT}/frame/8",
        "push button",
        "Sync now",
        state=states("showing", "visible"),
        box=(150, 380, 90, 28),
    )
    panel = Item(f"{ROOT}/frame/9", "panel", "", state=states(*SHOWN), box=(140, 420, 300, 100))
    save = Item(
        f"{ROOT}/frame/9/1", "push button", "Save", state=states(*SHOWN), box=(150, 430, 80, 30)
    )
    volume = Item(
        f"{ROOT}/frame/10",
        "slider",
        "Volume",
        state=states(*SHOWN),
        box=(150, 480, 100, 20),
        value=0.5,
    )
    archive = Item(
        f"{ROOT}/frame/11",
        "push button",
        "Archive 35",
        state=states("enabled", "sensitive", "visible"),
        box=(150, 900, 90, 28),
    )
    bar = Item(f"{ROOT}/frame/12", "menu bar", "", state=states(*SHOWN), box=(100, 100, 800, 28))
    file = Item(
        f"{ROOT}/frame/12/1",
        "menu",
        "File",
        state=states("expandable", *SHOWN),
        box=(102, 102, 40, 24),
    )
    sheet = Item(
        f"{ROOT}/frame/13",
        "canvas",
        "Sheet",
        state=states("focused", *SHOWN),
        box=(450, 150, 300, 300),
    )
    panel.children = [save]
    bar.children = [file]
    frame.children = [
        bar,
        label,
        check,
        search,
        user_label,
        user,
        password,
        size,
        sync,
        panel,
        volume,
        archive,
        sheet,
    ]
    return app


class FakeBus:
    """Answers the questions of the reader from a list of apps."""

    def __init__(self, apps: list[Item], pids: dict[str, int] | None = None) -> None:
        self.apps = apps
        self.pids = {app.bus: getattr(app, "pid", 0) for app in apps} | (pids or {})
        self.items = {item.path: item for app in apps for item in walk(app)}
        for app in apps:
            for item in walk(app):
                item.bus = app.bus
        self.sock = SimpleNamespace(sendall=self._take)
        self.outgoing_serial = itertools.count(1)
        self.replies: deque[Any] = deque()
        self.parser = Parser()
        self.calls: list[Any] = []
        self.fail_next = False

    def _take(self, data: bytes) -> None:
        self.parser.add_data(data)
        while (message := self.parser.get_next_message()) is not None:
            self.calls.append(message)
            reply = self._answer(message)
            if reply is not None:
                self.replies.append(reply)

    def receive(self, timeout: float | None = None) -> Any:
        if self.fail_next:
            self.fail_next = False
            raise ConnectionResetError("bus went away")
        if not self.replies:
            raise TimeoutError
        return self.replies.popleft()

    def _answer(self, message: Any) -> Any:
        fields = message.header.fields
        member = fields.get(HeaderFields.member)
        path, bus, body = (
            fields.get(HeaderFields.path),
            fields.get(HeaderFields.destination),
            message.body,
        )
        if bus == DAEMON and member == "GetConnectionUnixProcessID":
            return new_method_return(message, "u", (self.pids.get(body[0], 0),))
        if bus == REGISTRY:
            return new_method_return(
                message, "a(so)", ([(app.bus, app.path) for app in self.apps],)
            )
        item = self.items.get(path)
        if item is None:
            return new_error(message, "org.freedesktop.DBus.Error.UnknownObject", "gone")
        if item.hangs:
            return None
        if fields.get(HeaderFields.interface) == PROPERTIES:
            if body[1] == "CharacterCount":
                return new_method_return(message, "v", (("i", len(item.text or "")),))
            if body[1] == "CurrentValue":
                return new_method_return(message, "v", (("d", item.value),))
            if body[1] == "Description":
                return new_method_return(message, "v", (("s", item.description),))
            if body[1] == "ChildCount":
                empty = item.empty_first_time
                item.empty_first_time = False
                return new_method_return(message, "v", (("i", 0 if empty else len(item.children)),))
            return new_method_return(message, "v", (("s", item.name),))
        if member == "GetChildren":
            if item.empty_first_time:
                item.empty_first_time = False
                return new_method_return(message, "a(so)", ([],))
            return new_method_return(
                message, "a(so)", ([(child.bus, child.path) for child in item.children],)
            )
        if member == "GetState":
            return new_method_return(message, "au", ([item.state & 0xFFFFFFFF, item.state >> 32],))
        if member == "GetRoleName":
            return new_method_return(message, "s", (item.role,))
        if member == "GetExtents":
            return new_method_return(
                message,
                "(iiii)",
                (item.inside if body[0] == 1 and item.inside is not None else item.box,),
            )
        if member == "GetAttributes":
            return new_method_return(message, "a{ss}", (item.attributes,))
        if member == "GetRelationSet":
            relations = [(2, [(item.bus, path) for path in item.labels])] if item.labels else []
            return new_method_return(message, "a(ua(so))", (relations,))
        if member == "GetText":
            return new_method_return(message, "s", ((item.text or "")[body[0] : body[1]],))
        return new_error(message, "org.freedesktop.DBus.Error.UnknownMethod", member)


def walk(item: Item) -> list[Item]:
    return [item, *(child for children in item.children for child in walk(children))]


class FakeWindows:
    def __init__(self, window: Window | None = WINDOW) -> None:
        self.window = window

    def target(self) -> Window | None:
        return self.window

    def client_box(self, window: Window) -> tuple[int, int, int, int]:
        return window.box


class Buses:
    """Every new connection of the reader gets the next fake."""

    def __init__(self) -> None:
        self.fakes: list[FakeBus] = []
        self.made: list[FakeBus] = []

    def use(self, *apps: Item, pids: dict[str, int] | None = None) -> FakeBus:
        self.fakes.append(FakeBus(list(apps), pids))
        return self.fakes[-1]

    def connect(self, address: str) -> FakeBus:
        index = min(len(self.fakes), len(self.made) + 1) - 1
        self.made.append(self.fakes[index])
        return self.made[-1]


@pytest.fixture
def buses(monkeypatch: pytest.MonkeyPatch) -> Buses:
    made = Buses()
    monkeypatch.setattr(atspi, "open_dbus_connection", made.connect)
    monkeypatch.setattr(atspi, "_bus_address", lambda: "unix:path=/run/user/1000/at-spi/bus")
    monkeypatch.setattr(atspi.time, "sleep", lambda seconds: None)
    return made


def names(snapshot: Snapshot) -> list[str]:
    return [element.name for element in snapshot.elements]


def test_the_controls_of_a_window_with_names_states_and_values(buses: Buses) -> None:
    buses.use(tree())

    snapshot = atspi.AtspiSource(FakeWindows()).snapshot()

    assert (snapshot.app, snapshot.window, snapshot.source) == ("pcmanfm", "Files", "atspi")
    assert snapshot.note == ""
    assert [(e.role, e.name) for e in snapshot.elements] == [
        ("menuitem", "File"),
        ("text", "Dark mode"),
        ("checkbox", "Dark mode"),
        ("textbox", "Search"),
        ("text", "User name :"),
        ("textbox", "User name"),
        ("textbox", "Password"),
        ("combobox", ""),
        ("button", "Save"),
        ("slider", "Volume"),
        ("other", "Sheet"),
        ("button", "Sync now"),
        ("button", "Archive 35"),
    ]
    file, label, check, search, _, user, password, size, save, volume, sheet, sync, archive = (
        snapshot.elements
    )
    assert label.box == (150, 150, 90, 24)
    assert check.checked is True and check.center == (160, 190)
    assert search.value == "hello" and search.focused
    assert user.value == "" and user.box == (150, 260, 200, 26)
    assert password.value is None
    assert size.value == "Large" and size.name == ""
    assert sync.enabled is False
    assert save.box == (150, 430, 80, 30)
    assert volume.value == "0.5"
    assert sheet.focused and sheet.visible
    assert archive.visible is False and archive.enabled
    assert [e.id for e in snapshot.elements] == list(range(13))
    assert all(element.box[2] > 0 for element in snapshot.elements)


def test_the_app_is_found_by_its_title_when_a_sandbox_hides_its_process(buses: Buses) -> None:
    buses.use(tree(bus=":1.9", pid=0))

    snapshot = atspi.AtspiSource(FakeWindows()).snapshot()

    assert snapshot.window == "Files"
    assert "Search" in names(snapshot)


def test_a_window_that_counts_from_its_own_corner_is_placed_on_the_screen(buses: Buses) -> None:
    """GTK 4 tells every place as if its window stood at 0, 0, and in half size."""
    app = tree()
    frame = app.children[0]
    frame.box = frame.inside = (0, 0, 400, 300)
    for item in frame.children:
        x, y, width, height = item.box
        item.box = ((x - 100) // 2, (y - 100) // 2, width // 2, height // 2)
    buses.use(app)

    snapshot = atspi.AtspiSource(FakeWindows()).snapshot()

    check = next(element for element in snapshot.elements if element.role == "checkbox")
    label = next(
        element
        for element in snapshot.elements
        if element.role == "text" and element.name == "Dark mode"
    )
    assert check.box == (150, 180, 20, 20)
    assert label.box == (150, 150, 90, 24)


def test_an_app_that_does_not_answer_is_named_and_costs_only_the_time_given(buses: Buses) -> None:
    app = tree()
    app.children[0].hangs = True
    buses.use(app)

    snapshot = atspi.AtspiSource(FakeWindows()).snapshot(timeout_s=0.5)

    assert snapshot.elements == ()
    assert snapshot.note == (
        "pcmanfm did not answer in 0.5 seconds. It may be busy; look again when it responds."
    )


def test_a_page_that_shows_nothing_yet_is_asked_again(buses: Buses) -> None:
    app = tree()
    page = Item(
        f"{ROOT}/frame/page", "document web", "", state=states(*SHOWN), box=(120, 130, 500, 300)
    )
    page.empty_first_time = True
    page.children = [
        Item(f"{ROOT}/frame/page/1", "link", "Open", state=states(*SHOWN), box=(130, 140, 40, 20))
    ]
    app.children[0].children.append(page)
    buses.use(app)

    snapshot = atspi.AtspiSource(FakeWindows()).snapshot()

    assert "Open" in names(snapshot)
    assert snapshot.note == ""


def test_an_open_menu_comes_before_the_window(buses: Buses) -> None:
    app = tree()
    menu = Item(f"{ROOT}/menu", "popup menu", "", state=states(*SHOWN), box=(102, 126, 180, 60))
    menu.children = [
        Item(
            f"{ROOT}/menu/1", "menu item", "New tab", state=states(*SHOWN), box=(102, 126, 180, 30)
        ),
        Item(
            f"{ROOT}/menu/2",
            "check menu item",
            "Hidden files",
            state=states("checked", *SHOWN),
            box=(102, 156, 180, 30),
        ),
    ]
    app.children.append(menu)
    buses.use(app)

    snapshot = atspi.AtspiSource(FakeWindows()).snapshot()

    assert [e.name for e in snapshot.elements[:2]] == ["New tab", "Hidden files"]
    assert snapshot.elements[1].checked is True


def test_a_bus_that_went_away_is_reopened_on_the_next_look(buses: Buses) -> None:
    buses.use(tree())
    source = atspi.AtspiSource(FakeWindows())
    source.snapshot()
    buses.made[-1].fail_next = True

    # The look that lost the bus says so, the next one connects anew.
    assert "bus went away" in source.snapshot().note
    assert "Search" in names(source.snapshot())
    assert len(buses.made) == 2


class Connection:
    """The session bus of the desktop, asked once for the address of the accessibility bus."""

    def __init__(self, address_of: bool = True) -> None:
        self.asked: list[Any] = []
        self.address_of = address_of

    def __enter__(self) -> Connection:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def send_and_get_reply(self, message: Any, timeout: float = 0) -> Any:
        self.asked.append(message)
        if message.header.fields[HeaderFields.member] == "Set":
            return new_method_return(message, None, ())
        if not self.address_of:
            return new_error(message, "org.freedesktop.DBus.Error.ServiceUnknown", "no service")
        return new_method_return(message, "s", ("unix:abstract=/tmp/dbus-1,guid=5",))


@pytest.mark.parametrize(
    ("environment", "session"),
    [
        ({}, "unix:path=/run/user/1000/bus"),
        ({"DBUS_SESSION_BUS_ADDRESS": "unix:path=/tmp/other"}, "unix:path=/tmp/other"),
    ],
)
def test_the_first_question_switches_accessibility_on_and_finds_the_bus(
    monkeypatch: pytest.MonkeyPatch, environment: dict[str, str], session: str
) -> None:
    monkeypatch.delenv("DBUS_SESSION_BUS_ADDRESS", raising=False)
    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    monkeypatch.setenv("XDG_RUNTIME_DIR", "/run/user/1000")
    for name, value in environment.items():
        monkeypatch.setenv(name, value)
    connection = Connection()
    opened: list[str] = []
    monkeypatch.setattr(
        atspi, "open_dbus_connection", lambda address: opened.append(address) or connection
    )

    assert atspi._bus_address() == "unix:abstract=/tmp/dbus-1,guid=5"

    assert opened == [session]
    switch, question = connection.asked
    assert switch.header.fields[HeaderFields.member] == "Set"
    assert switch.body == ("org.a11y.Status", "IsEnabled", ("b", True))
    assert question.header.fields[HeaderFields.member] == "GetAddress"
    assert question.header.fields[HeaderFields.destination] == "org.a11y.Bus"


def test_a_desktop_without_an_accessibility_service_says_what_to_do(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os, "getuid", lambda: 1000, raising=False)
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/run/user/1000/bus")
    monkeypatch.setattr(atspi, "open_dbus_connection", lambda address: Connection(False))

    with pytest.raises(
        RuntimeError, match="no accessibility service. Install the package at-spi2-core"
    ):
        atspi._bus_address()


def test_atspi_marks_only_title_bar_close_buttons_as_closing_window(buses: Buses) -> None:
    app = Item(ROOT, "application", "gedit", state=states(*SHOWN), box=(100, 100, 800, 600))
    app.bus, app.pid = ":1.7", 4242
    frame = Item(
        f"{ROOT}/frame",
        "frame",
        " Files ",
        state=states("active", *SHOWN),
        box=(100, 100, 800, 600),
        inside=(100, 100, 800, 600),
    )
    title_bar = Item(
        f"{ROOT}/frame/title",
        "title bar",
        "",
        state=states(*SHOWN),
        box=(100, 100, 800, 32),
    )
    title_min = Item(
        f"{ROOT}/frame/title/min",
        "push button",
        "Minimize",
        state=states(*SHOWN),
        box=(820, 102, 24, 24),
    )
    title_close = Item(
        f"{ROOT}/frame/title/close",
        "push button",
        "Close",
        state=states(*SHOWN),
        box=(860, 102, 24, 24),
    )
    dialog_panel = Item(
        f"{ROOT}/frame/dialog",
        "panel",
        "",
        state=states(*SHOWN),
        box=(200, 200, 400, 200),
    )
    dialog_close = Item(
        f"{ROOT}/frame/dialog/close",
        "push button",
        "Close",
        state=states(*SHOWN),
        box=(500, 350, 80, 30),
    )
    title_bar.children = [title_min, title_close]
    dialog_panel.children = [dialog_close]
    frame.children = [title_bar, dialog_panel]
    app.children = [frame]
    buses.use(app)

    snapshot = atspi.AtspiSource(FakeWindows()).snapshot()

    assert [(e.name, e.closes_window) for e in snapshot.elements] == [
        ("Minimize", False),
        ("Close", True),
        ("Close", False),
    ]
