from __future__ import annotations

import pytest

import localdive.a11y as a11y
from localdive.a11y import atspi, ax, uia
from localdive.a11y.base import (
    ATSPI_ROLES,
    AX_ROLES,
    UIA_ROLES,
    TraversalBudget,
    clean_name,
    keep_element,
    map_box,
    normalize_role,
)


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
    [
        ("linux", atspi, "_load_atspi"),
        ("win32", uia, "_load_uia"),
        ("darwin", ax, "_load_ax"),
    ],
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


def test_make_source_handles_missing_atspi_typelib(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing() -> None:
        raise ValueError("Namespace Atspi not available")

    monkeypatch.setattr(a11y.sys, "platform", "linux")
    monkeypatch.setattr(atspi, "_load_atspi", missing)
    snapshot = a11y.make_source().snapshot()
    assert snapshot.source == "none"
    assert "Namespace Atspi not available" in snapshot.note


def test_make_source_handles_unknown_platform(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(a11y.sys, "platform", "plan9")
    snapshot = a11y.make_source().snapshot()
    assert snapshot.source == "none"
    assert "plan9" in snapshot.note


@pytest.mark.parametrize("platform", ["linux", "win32", "darwin"])
def test_make_source_never_raises(monkeypatch: pytest.MonkeyPatch, platform: str) -> None:
    """Windows answers with OSError when a COM class is missing."""

    def fail() -> None:
        raise OSError("[WinError -2147221005] Invalid class string")

    monkeypatch.setattr(a11y.sys, "platform", platform)
    for module, name in ((atspi, "_load_atspi"), (uia, "_load_uia"), (ax, "_load_ax")):
        monkeypatch.setattr(module, name, fail)

    snapshot = a11y.make_source().snapshot()

    assert snapshot.elements == ()
    assert "Invalid class string" in snapshot.note
