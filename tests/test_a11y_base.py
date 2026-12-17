from __future__ import annotations

from types import SimpleNamespace

import pytest

import localdive.a11y as a11y
from localdive.a11y import atspi, ax, base, uia
from localdive.a11y.base import (
    ATSPI_ROLES,
    AX_ROLES,
    UIA_ROLES,
    TraversalBudget,
    clean_name,
    clip,
    flatten,
    keep_element,
    map_box,
    normalize_role,
)
from localdive.a11y.types import Element
from localdive.perception.windows import NoWindows, Window


def test_clean_name_collapses_whitespace_and_caps_length() -> None:
    assert clean_name("  Save\n\tchanges  ") == "Save changes"
    assert clean_name("x" * 140) == "x" * 120
    assert clean_name(None) == ""


def test_role_tables_normalize_backend_names() -> None:
    assert normalize_role("push-button", ATSPI_ROLES) == "button"
    assert normalize_role(50004, UIA_ROLES) == "textbox"
    assert normalize_role("ControlType.Hyperlink", UIA_ROLES) == "link"
    assert normalize_role("AXButton", AX_ROLES, "AXSwitch") == "switch"
    assert normalize_role("unknown", ATSPI_ROLES) == "other"
    assert normalize_role("label", ATSPI_ROLES) == "text"
    assert normalize_role("toggle button", ATSPI_ROLES) == "button"


def test_map_box_uses_monitor_origin_and_display_scale() -> None:
    assert map_box((20, 40, 80, 30), origin=(1000, -200), scale=2.0) == (
        510,
        -80,
        40,
        15,
    )
    with pytest.raises(ValueError, match="scale must be positive"):
        map_box((0, 0, 1, 1), scale=0)


@pytest.mark.parametrize(
    ("role", "kwargs", "expected"),
    [
        ("button", {"enabled": True, "focused": False}, True),
        ("button", {"enabled": False, "focused": False}, False),
        ("other", {"enabled": True, "focused": False}, False),
        ("other", {"enabled": False, "focused": True}, True),
        (
            "button",
            {"enabled": True, "focused": False, "offscreen": True},
            False,
        ),
        ("button", {"enabled": True, "focused": False, "on_screen": False}, False),
        ("button", {"enabled": True, "focused": False, "showing": False}, False),
        ("button", {"enabled": True, "focused": False, "visible": False}, False),
    ],
)
def test_keep_element_filters(role: str, kwargs: dict[str, bool], expected: bool) -> None:
    assert keep_element(role, (0, 0, 10, 20), **kwargs) is expected


@pytest.mark.parametrize("box", [(0, 0, 0, 10), (0, 0, 10, 0), (0, 0, -1, 10)])
def test_keep_element_rejects_empty_boxes(box: tuple[int, int, int, int]) -> None:
    assert not keep_element("button", box, enabled=True, focused=False)


def test_traversal_budget_stops_at_node_limit() -> None:
    budget = TraversalBudget(1, 10, lambda: 0.0)
    assert budget.visit()
    assert not budget.visit()
    assert budget.visited == 1
    assert "1-node budget" in budget.note


def test_traversal_budget_stops_at_timeout() -> None:
    times = iter([0.0, 0.25, 2.0])
    budget = TraversalBudget(10, 1.0, lambda: next(times))
    assert budget.visit()
    assert not budget.visit()
    assert budget.note == "snapshot timed out"


class FakeWindows:
    note = "no window is open"

    def __init__(self, window: Window | None = None) -> None:
        self.window = window
        self.asked: list[Window] = []

    def target(self) -> Window | None:
        return self.window

    def read_into(self, window: Window, deadline: float) -> tuple[list[Element], str]:
        self.asked.append(window)
        return [control("button", "Save", box=(10, 20, 80, 30))], ""


class Source(base.TreeSource):
    name = "fake"

    def __init__(self, windows: FakeWindows, answer: object = None) -> None:
        super().__init__(windows)
        self.answer = answer

    def read(self, window: Window, deadline: float) -> tuple[list[Element], str]:
        if isinstance(self.answer, Exception):
            raise self.answer
        return self._windows.read_into(window, deadline)  # type: ignore[attr-defined]


WINDOW = Window(7, " Files\n ", "pcmanfm", 12, (0, 0, 800, 600), focused=True)


def test_null_source_returns_explanatory_empty_snapshot() -> None:
    snapshot = a11y.NullSource("backend missing").snapshot()
    assert snapshot.source == "none"
    assert snapshot.elements == ()
    assert snapshot.note == "backend missing"


@pytest.mark.parametrize(
    ("platform", "module", "class_name"),
    [
        ("linux", atspi, "AtspiSource"),
        ("win32", uia, "UiaSource"),
        ("darwin", ax, "AxSource"),
    ],
)
def test_make_source_selects_platform(
    monkeypatch: pytest.MonkeyPatch,
    platform: str,
    module: object,
    class_name: str,
) -> None:
    selected = object()
    monkeypatch.setattr(a11y.sys, "platform", platform)
    monkeypatch.setattr(module, class_name, lambda: selected)
    assert a11y.make_source() is selected


@pytest.mark.parametrize(
    ("platform", "module", "loader_name"),
    [("win32", uia, "_load_uia"), ("darwin", ax, "_load_ax")],
)
def test_make_source_handles_missing_dependency(
    monkeypatch: pytest.MonkeyPatch,
    platform: str,
    module: object,
    loader_name: str,
) -> None:
    def missing() -> None:
        raise ImportError("test dependency missing")

    monkeypatch.setattr(a11y.sys, "platform", platform)
    monkeypatch.setattr(module, loader_name, missing)
    snapshot = a11y.make_source().snapshot()
    assert snapshot.source == "none"
    assert "test dependency missing" in snapshot.note


def test_make_source_on_linux_needs_no_bus_until_a_window_is_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connections: list[str] = []

    class SessionBus:
        def __enter__(self) -> SessionBus:
            return self

        def __exit__(self, *_: object) -> None:
            pass

        def send_and_get_reply(self, *_: object, **__: object) -> SimpleNamespace:
            return SimpleNamespace(
                header=SimpleNamespace(message_type=atspi.MessageType.method_return),
                body=("unix:path=/fake/accessibility",),
            )

    def connect(address: str) -> SessionBus:
        connections.append(address)
        return SessionBus()

    def missing(address: object, clock: object) -> None:
        raise FileNotFoundError("no session bus")

    monkeypatch.setattr(a11y.sys, "platform", "linux")
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/fake/session")
    monkeypatch.setenv("XDG_RUNTIME_DIR", "/fake/runtime")
    monkeypatch.setattr(atspi, "open_dbus_connection", connect)
    monkeypatch.setattr(atspi, "_Bus", missing)
    source = a11y.make_source()
    assert type(source).__name__ == "AtspiSource"
    assert connections == []

    monkeypatch.setattr(source, "_windows", NoWindows("Wayland: windows cannot be listed"))
    assert source.snapshot().note == "Wayland: windows cannot be listed"
    assert connections == []
    monkeypatch.setattr(source, "_windows", FakeWindows(WINDOW))
    snapshot = source.snapshot()
    assert connections == ["unix:path=/fake/session"]
    assert snapshot.elements == ()
    assert snapshot.note == "The controls of this window cannot be read: no session bus"


def test_make_source_handles_unknown_platform(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(a11y.sys, "platform", "plan9")
    snapshot = a11y.make_source().snapshot()
    assert snapshot.source == "none"
    assert "plan9" in snapshot.note


@pytest.mark.parametrize("platform", ["linux", "win32", "darwin"])
def test_make_source_never_raises(monkeypatch: pytest.MonkeyPatch, platform: str) -> None:
    """Windows answers with OSError when a COM class is missing."""

    def fail(*_: object, **__: object) -> None:
        raise OSError("[WinError -2147221005] Invalid class string")

    monkeypatch.setattr(a11y.sys, "platform", platform)
    for module, name in ((atspi, "AtspiSource"), (uia, "UiaSource"), (ax, "AxSource")):
        monkeypatch.setattr(module, name, fail)

    snapshot = a11y.make_source().snapshot()

    assert snapshot.elements == ()
    assert "Invalid class string" in snapshot.note


def control(
    role: str,
    name: str = "",
    box: tuple[int, int, int, int] = (0, 0, 10, 10),
    **fields: object,
) -> Element:
    return Element(0, role, name, None, box, **fields)  # type: ignore[arg-type]


def node(element: Element, *children: base.Node, area=base.ANYWHERE, **fields: object) -> base.Node:
    return base.Node(element, area, children=list(children), **fields)  # type: ignore[arg-type]


def test_clip_cuts_a_box_to_the_part_inside_an_area() -> None:
    assert clip((10, 10, 30, 30), (0, 0, 25, 100)) == (10, 10, 15, 30)
    assert clip((10, 10, 30, 30), (50, 50, 25, 25)) == (50, 50, 0, 0)


def test_flatten_names_a_control_by_its_text_and_leaves_the_text_out() -> None:
    window = node(
        control("other", box=(0, 0, 400, 300)),
        node(
            control("button", box=(10, 10, 80, 30)), node(control("text", "Save", (12, 12, 40, 20)))
        ),
        node(
            control("listitem", box=(10, 50, 80, 20)),
            node(control("text", "Report.txt", (12, 52, 60, 16))),
        ),
        node(control("text", "Files", (10, 100, 50, 20))),
        node(
            control("button", "Open", (10, 130, 80, 30)),
            node(control("text", "Open", (12, 132, 40, 20))),
        ),
    )

    found = list(flatten(window))

    assert [(element.role, element.name) for element in found] == [
        ("button", "Save"),
        ("listitem", "Report.txt"),
        ("text", "Files"),
        ("button", "Open"),
    ]


def test_flatten_keeps_a_second_text_and_the_thing_that_has_the_focus() -> None:
    window = node(
        control("other"),
        node(control("text", "Page 1", box=(0, 0, 50, 20))),
        node(control("text", "Page 2", box=(0, 30, 50, 20))),
        node(control("other", "Cursor", box=(0, 60, 2, 16), focused=True)),
    )

    assert [(element.role, element.name, element.focused) for element in flatten(window)] == [
        ("text", "Page 1", False),
        ("text", "Page 2", False),
        ("other", "Cursor", True),
    ]


def test_flatten_cuts_what_is_scrolled_out_of_sight_and_marks_it() -> None:
    area = (0, 100, 200, 100)
    panel = node(
        control("other", box=(0, 100, 200, 400)),
        node(control("button", "Top", box=(10, 110, 80, 30)), area=area),
        node(control("button", "Half", box=(10, 180, 80, 30)), area=area),
        node(control("button", "Gone", box=(10, 300, 80, 30)), area=area),
    )

    found = {element.name: element for element in flatten(panel)}

    assert found["Top"].box == (10, 110, 80, 30) and found["Top"].visible
    assert found["Half"].box == (10, 180, 80, 20) and found["Half"].visible
    assert found["Gone"].visible is False


def test_flatten_drops_what_the_control_around_it_says_again() -> None:
    button = node(control("button", "Save", box=(10, 10, 80, 30)))
    button.children.append(node(control("button", "Save", box=(10, 10, 80, 30))))
    window = node(control("other"), button)

    assert [element.name for element in flatten(window)] == ["Save"]


def test_a_field_without_a_name_takes_the_text_beside_or_above_it() -> None:
    field = control("textbox", "", box=(110, 10, 100, 24))
    beside = control("text", "Search:", box=(10, 10, 80, 24))
    above = control("textbox", "", box=(110, 100, 100, 24))
    label = control("text", "Your name", box=(110, 60, 100, 24))

    assert base.name_fields([field, beside])[0].name == "Search"
    assert base.name_fields([above, label])[0].name == "Your name"
    assert (
        base.name_fields([control("textbox", "Given", box=(0, 0, 1, 1)), beside])[0].name == "Given"
    )


def test_a_sentence_is_no_label_and_another_control_keeps_its_text() -> None:
    sentence = control(
        "text", "Enter the address of the server you want to reach.", (10, 10, 200, 24)
    )
    field = control("textbox", "", box=(110, 10, 100, 24))
    between = control("button", "Go", box=(60, 10, 40, 24))
    far = control("textbox", "", box=(400, 10, 100, 24))

    assert base.name_fields([field, sentence])[0].name == ""
    assert (
        base.name_fields([field, between, control("text", "Server", (10, 10, 40, 24))])[0].name
        == ""
    )
    assert base.name_fields([far, control("text", "Search", (10, 10, 80, 24))])[0].name == ""


def test_arrange_numbers_what_is_seen_and_keeps_the_rest_behind() -> None:
    elements = [
        control("button", "Sync now", enabled=False),
        control("button", "Save"),
        control("button", "", box=(0, 0, 0, 10)),
        control("text", ""),
        control("button", "Archive 35", visible=False),
    ]

    ordered, note = base.arrange(elements, 200)

    assert [(element.id, element.name) for element in ordered] == [
        (0, "Save"),
        (1, "Sync now"),
        (2, "Archive 35"),
    ]
    assert ordered[1].enabled is False
    assert ordered[2].visible is False
    assert note == ""


def test_arrange_tells_when_it_had_to_stop() -> None:
    elements = [control("button", f"B{number}") for number in range(5)]

    ordered, note = base.arrange(elements, 3)

    assert [element.name for element in ordered] == ["B0", "B1", "B2"]
    assert note == "the first 3 of 5 elements"


def test_arrange_never_returns_more_than_the_limit() -> None:
    elements = [
        control("text", "Page title"),
        control("button", "Save"),
        control("button", "Sync", enabled=False),
        control("button", "Archive", visible=False),
    ]

    ordered, note = base.arrange(elements, 2)

    assert [element.name for element in ordered] == ["Page title", "Save"]
    assert note == "the first 2 of 4 elements"


def test_snapshot_reads_the_window_it_is_asked_for_and_numbers_what_it_finds() -> None:
    windows = FakeWindows()
    source = Source(windows)

    snapshot = source.snapshot(window=WINDOW)

    assert source.snapshot(window=WINDOW).elements == snapshot.elements
    assert windows.asked == [WINDOW, WINDOW]
    assert (snapshot.app, snapshot.window, snapshot.source) == ("pcmanfm", "Files", "fake")
    assert snapshot.note == ""
    assert snapshot.elements[0].id == 0


def test_snapshot_takes_the_target_window_when_none_is_given() -> None:
    windows = FakeWindows(WINDOW)

    snapshot = Source(windows).snapshot(timeout_s=0.5)

    assert windows.asked == [WINDOW]
    assert snapshot.window == "Files"


def test_snapshot_says_why_there_is_nothing() -> None:
    assert Source(FakeWindows()).snapshot().note == "no window is open"
    failing = Source(FakeWindows(WINDOW), OSError("the app closed its tree"))
    assert (
        failing.snapshot().note
        == "The controls of this window cannot be read: the app closed its tree"
    )
    empty = Source(FakeWindows(WINDOW))
    empty.read = lambda window, deadline: ([], "the page shows no controls yet")  # type: ignore[method-assign]
    assert empty.snapshot().note == "the page shows no controls yet"
