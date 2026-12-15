from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from localdive.a11y import atspi

STATE_TYPE = SimpleNamespace(
    STATE_ACTIVE="active",
    STATE_ENABLED="enabled",
    STATE_FOCUSED="focused",
    STATE_CHECKED="checked",
    STATE_SHOWING="showing",
    STATE_VISIBLE="visible",
)
VISIBLE = {"enabled", "showing", "visible"}


class FakeStates:
    def __init__(self, states: set[str]) -> None:
        self._states = states

    def contains(self, state: str) -> bool:
        return state in self._states


class FakeText:
    def __init__(self, value: str) -> None:
        self.value = value

    def get_character_count(self) -> int:
        return len(self.value)

    def get_text(self, start: int, end: int) -> str:
        return self.value[start:end]


class FakeValue:
    def __init__(self, value: float) -> None:
        self.value = value

    def get_current_value(self) -> float:
        return self.value


class FakeNode:
    def __init__(
        self,
        *,
        name: str = "",
        role: str = "frame",
        states: set[str] | None = None,
        box: tuple[int, int, int, int] = (0, 0, 100, 100),
        children: list[FakeNode] | None = None,
        text: str | None = None,
        value: float | None = None,
    ) -> None:
        self.name = name
        self.role = role
        self.states = FakeStates(states or set())
        self.box = box
        self.children = children or []
        self.text = text
        self.value = value

    def get_name(self) -> str:
        return self.name

    def get_role_name(self) -> str:
        return self.role

    def get_state_set(self) -> FakeStates:
        return self.states

    def get_child_count(self) -> int:
        return len(self.children)

    def get_child_at_index(self, index: int) -> FakeNode:
        return self.children[index]

    def get_extents(self, coordinate_type: str) -> SimpleNamespace:
        assert coordinate_type == "screen"
        x, y, width, height = self.box
        return SimpleNamespace(x=x, y=y, width=width, height=height)

    def get_text_iface(self) -> FakeText:
        if self.text is None:
            raise NotImplementedError
        return FakeText(self.text)

    def get_value_iface(self) -> FakeValue:
        if self.value is None:
            raise NotImplementedError
        return FakeValue(self.value)


class FakeAtspi:
    StateType = STATE_TYPE
    CoordType = SimpleNamespace(SCREEN="screen")

    def __init__(self, desktop: FakeNode) -> None:
        self.desktop = desktop

    def get_desktop(self, index: int) -> FakeNode:
        assert index == 0
        return self.desktop


def make_source(
    monkeypatch: pytest.MonkeyPatch,
    window: FakeNode,
    clock: Any = None,
) -> atspi.AtspiSource:
    app = FakeNode(name="  Editor\n", children=[window])
    desktop = FakeNode(children=[app])
    monkeypatch.setattr(atspi, "_load_atspi", lambda: FakeAtspi(desktop))
    kwargs: dict[str, Any] = {"origin": (1000, -200), "scale": 2.0}
    if clock is not None:
        kwargs["clock"] = clock
    return atspi.AtspiSource(**kwargs)


def test_atspi_snapshot_maps_filters_and_reads_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    button = FakeNode(
        name="  Run\n now ",
        role="push-button",
        states=VISIBLE,
        box=(20, 40, 80, 30),
    )
    field = FakeNode(
        name="Query",
        role="entry",
        states=VISIBLE,
        box=(20, 100, 120, 40),
        text="hello",
    )
    checkbox = FakeNode(
        name="Enabled",
        role="check-box",
        states=VISIBLE | {"checked"},
        box=(20, 150, 30, 30),
    )
    slider = FakeNode(
        name="Volume", role="slider", states=VISIBLE, box=(20, 200, 100, 20), value=2.5
    )
    focused_custom = FakeNode(
        name="Custom", role="canvas", states=VISIBLE | {"focused"}, box=(20, 240, 30, 30)
    )
    skipped = [
        FakeNode(role="push-button", states={"showing", "visible"}),
        FakeNode(role="push-button", states={"enabled", "visible"}),
        FakeNode(role="push-button", states={"enabled", "showing"}),
        FakeNode(role="push-button", states=VISIBLE, box=(0, 0, 0, 20)),
    ]
    window = FakeNode(
        name=" Main\n Window ",
        states=VISIBLE | {"active"},
        children=[button, field, checkbox, slider, focused_custom, *skipped],
    )

    snapshot = make_source(monkeypatch, window).snapshot()

    assert snapshot.app == "Editor"
    assert snapshot.window == "Main Window"
    assert snapshot.source == "atspi"
    assert snapshot.note == ""
    assert [element.id for element in snapshot.elements] == list(range(5))
    assert [element.role for element in snapshot.elements] == [
        "button",
        "textbox",
        "checkbox",
        "slider",
        "other",
    ]
    assert snapshot.elements[0].name == "Run now"
    assert snapshot.elements[0].box == (510, -80, 40, 15)
    assert snapshot.elements[1].value == "hello"
    assert snapshot.elements[2].checked is True
    assert snapshot.elements[3].value == "2.5"
    assert snapshot.elements[4].focused is True


def test_atspi_snapshot_enforces_depth_first_node_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = FakeNode(name="First", role="push-button", states=VISIBLE)
    second = FakeNode(name="Second", role="push-button", states=VISIBLE)
    group = FakeNode(role="panel", states=VISIBLE, children=[first])
    window = FakeNode(states=VISIBLE | {"active"}, children=[group, second])

    snapshot = make_source(monkeypatch, window).snapshot(max_elements=3)

    assert [element.name for element in snapshot.elements] == ["First"]
    assert "3-node budget" in snapshot.note


def test_atspi_snapshot_stops_at_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    button = FakeNode(name="Late", role="push-button", states=VISIBLE)
    window = FakeNode(states=VISIBLE | {"active"}, children=[button])
    times = iter([0.0, 0.0, 0.0, 2.0])
    source = make_source(monkeypatch, window, clock=lambda: next(times))

    snapshot = source.snapshot(timeout_s=1.0)

    assert snapshot.elements == ()
    assert snapshot.note == "snapshot timed out"
