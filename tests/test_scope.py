from pathlib import Path

import pytest

from fake_desktop import Desktop, Pane
from localdive import report
from localdive.agent.result import CommandFailed
from localdive.agent.scope import ScopedWindows, scoped


def two_apps() -> tuple[Desktop, Pane, Pane]:
    """A browser in front of a notes window."""
    page = Pane(1, "Start Page", app="Browser")
    notes = Pane(2, "Shopping list", app="Notes")
    return Desktop(page, notes), page, notes


def test_target_is_the_window_of_the_app_even_when_another_app_is_in_front() -> None:
    desktop, _, notes = two_apps()

    assert desktop.target().app == "Browser"
    assert ScopedWindows(desktop, "notes").target().id == notes.id


def test_own_and_launcher_windows_never_count_as_the_app() -> None:
    terminal = Pane(1, "localdive", app="Notes", launcher=True)
    bar = Pane(2, "localdive", app="Notes", own=True)
    desktop = Desktop(terminal, bar)

    assert ScopedWindows(desktop, "Notes").target() is None


def test_bring_forward_raises_the_app_when_another_app_is_in_front() -> None:
    desktop, _, notes = two_apps()

    window = ScopedWindows(desktop, "Notes").bring_forward()

    assert window.id == notes.id and window.focused
    assert desktop.events == [("activate", "Shopping list")]


def test_bring_forward_leaves_the_app_alone_when_it_is_in_front() -> None:
    desktop, page, _ = two_apps()

    ScopedWindows(desktop, "Browser").bring_forward()

    assert desktop.events == []
    assert desktop.active is page


def test_an_app_without_a_window_names_the_app_and_the_open_ones() -> None:
    desktop, _, _ = two_apps()

    with pytest.raises(CommandFailed) as raised:
        ScopedWindows(desktop, "Calculator").bring_forward()

    assert raised.value.code == "not_found"
    assert "Calculator" in str(raised.value)
    assert "Apps with a window now: Browser, Notes." in raised.value.fix
    assert desktop.events == []


def test_an_app_that_cannot_come_forward_names_the_app() -> None:
    desktop, _, notes = two_apps()
    desktop.stubborn.add(notes.id)

    with pytest.raises(CommandFailed) as raised:
        ScopedWindows(desktop, "Notes").bring_forward()

    assert raised.value.code == "needs_user"
    assert "Notes could not be brought to the front" in str(raised.value)


def test_no_app_keeps_the_source() -> None:
    desktop, _, _ = two_apps()

    assert scoped(desktop, None) is desktop
    assert scoped(desktop, "  ") is desktop
    assert isinstance(scoped(desktop, " Notes "), ScopedWindows)
    with pytest.raises(ValueError):
        ScopedWindows(desktop, " ")


def test_the_run_log_names_the_scope_next_to_planner_and_profile(tmp_path: Path) -> None:
    config = {"planner": "decision", "profile": "tiny"}
    report.RunLog(tmp_path / "scoped.log", "Add milk", config, scope="Notes")
    report.RunLog(tmp_path / "plain.log", "Add milk", config)

    assert "planner: decision, profile: tiny, scope: Notes" in (tmp_path / "scoped.log").read_text()
    plain = (tmp_path / "plain.log").read_text()
    assert "planner: decision, profile: tiny\n" in plain and "scope" not in plain
