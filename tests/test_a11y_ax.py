from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from localdive.a11y import ax
from localdive.perception.windows import Window


class FakeValueRef:
    def __init__(self, value: tuple[float, float]) -> None:
        self.value = value


class FakeElement:
    def __init__(self, **attributes: Any) -> None:
        self.attributes: dict[str, Any] = {
            "AXRole": "AXCustom",
            "AXEnabled": True,
            "AXFocused": False,
            "AXPosition": FakeValueRef((0, 0)),
            "AXSize": FakeValueRef((100, 100)),
            "AXVisible": True,
            "AXHidden": False,
        }
        self.attributes.update(attributes)


WINDOW = Window(9, " Main\n Window ", "Editor", 123, (0, 0, 800, 600), focused=True)


class FakeWindows:
    def target(self) -> Window | None:
        return WINDOW


def make_source(
    monkeypatch: pytest.MonkeyPatch,
    window: FakeElement,
    *,
    trusted: bool = True,
    clock: Any = None,
) -> ax.AxSource:
    other = FakeElement(AXWindowNumber=8, AXChildren=[FakeElement(AXRole="AXButton")])
    window.attributes["AXWindowNumber"] = 9
    ax_application = FakeElement(AXWindows=[other, window], AXFocusedWindow=other)

    def copy_attribute(element: FakeElement, name: str, output: None) -> tuple[int, Any]:
        assert output is None
        if name not in element.attributes:
            return 1, None
        return 0, element.attributes[name]

    def create_application(pid: int) -> FakeElement:
        assert pid == 123
        return ax_application

    def get_value(value: FakeValueRef, value_type: str, output: None) -> tuple[bool, tuple]:
        assert value_type in {"point", "size"}
        assert output is None
        return True, value.value

    services = SimpleNamespace(
        AXIsProcessTrusted=lambda: trusted,
        AXUIElementCopyAttributeValue=copy_attribute,
        AXUIElementCreateApplication=create_application,
        AXValueGetValue=get_value,
        kAXValueTypeCGPoint="point",
        kAXValueTypeCGSize="size",
    )
    monkeypatch.setattr(ax, "_load_ax", lambda: services)
    monkeypatch.setattr(ax, "_window_id", lambda element: element.attributes["AXWindowNumber"])
    return ax.AxSource(FakeWindows(), clock=clock)


def test_ax_snapshot_maps_filters_and_reads_values(monkeypatch: pytest.MonkeyPatch) -> None:
    button = FakeElement(
        AXRole="AXButton",
        AXTitle="  Run\n now ",
        AXPosition=FakeValueRef((20, 40)),
        AXSize=FakeValueRef((80, 30)),
    )
    field = FakeElement(AXRole="AXTextField", AXTitle="Query", AXValue="hello")
    checkbox = FakeElement(AXRole="AXCheckBox", AXTitle="Enabled", AXValue=1)
    switch = FakeElement(AXRole="AXCheckBox", AXSubrole="AXSwitch", AXValue=0)
    link = FakeElement(AXRole="AXLink", AXTitle="", AXDescription=" Open\n site ")
    focused_custom = FakeElement(AXTitle="Custom", AXEnabled=False, AXFocused=True)
    skipped = [
        FakeElement(AXRole="AXButton", AXEnabled=False),
        FakeElement(AXRole="AXButton", AXHidden=True),
        FakeElement(AXRole="AXButton", AXVisible=False),
        FakeElement(AXRole="AXButton", AXSize=FakeValueRef((0, 20))),
    ]
    window = FakeElement(
        AXRole="AXWindow",
        AXTitle=" Main\n Window ",
        AXChildren=[button, field, checkbox, switch, link, focused_custom, *skipped],
    )

    snapshot = make_source(monkeypatch, window).snapshot()

    assert snapshot.app == "Editor"
    assert snapshot.window == "Main Window"
    assert snapshot.source == "ax"
    assert snapshot.note == ""
    assert [element.id for element in snapshot.elements] == list(range(6))
    assert [element.role for element in snapshot.elements] == [
        "button",
        "textbox",
        "checkbox",
        "switch",
        "link",
        "other",
    ]
    assert snapshot.elements[0].name == "Run now"
    assert snapshot.elements[0].box == (20, 40, 80, 30)
    assert snapshot.elements[1].value == "hello"
    assert snapshot.elements[2].checked is True
    assert snapshot.elements[3].checked is False
    assert snapshot.elements[4].name == "Open site"
    assert snapshot.elements[5].focused is True


def test_ax_snapshot_reports_missing_permission(monkeypatch: pytest.MonkeyPatch) -> None:
    snapshot = make_source(monkeypatch, FakeElement(), trusted=False).snapshot()

    assert snapshot.source == "none"
    assert snapshot.elements == ()
    assert "System Settings > Privacy & Security > Accessibility" in snapshot.note


def test_ax_snapshot_enforces_depth_first_node_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = FakeElement(AXRole="AXButton", AXTitle="First")
    second = FakeElement(AXRole="AXButton", AXTitle="Second")
    group = FakeElement(AXRole="AXGroup", AXChildren=[first])
    window = FakeElement(AXRole="AXWindow", AXChildren=[group, second])

    snapshot = make_source(monkeypatch, window).snapshot(max_elements=3)

    assert [element.name for element in snapshot.elements] == ["First"]
    assert "3-node budget" in snapshot.note


def test_ax_snapshot_stops_at_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    window = FakeElement(AXRole="AXWindow", AXChildren=[FakeElement(AXRole="AXButton")])
    times = iter([0.0, 0.0, 2.0])
    source = make_source(monkeypatch, window, clock=lambda: next(times))

    snapshot = source.snapshot(timeout_s=1.0)

    assert snapshot.elements == ()
    assert snapshot.note == "snapshot timed out"
