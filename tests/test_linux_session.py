from pathlib import Path

import pytest

from localdive import linux_session
from localdive.report import fix_for


@pytest.fixture(autouse=True)
def no_session(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in linux_session.NAMES:
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)
    monkeypatch.setattr(linux_session, "_session_manager", lambda: {})


def test_a_given_display_stays(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("DISPLAY", ":7")
    monkeypatch.setattr(linux_session, "_session_manager", lambda: {"DISPLAY": ":0"})

    assert linux_session.adopt_desktop(tmp_path)
    assert linux_session.os.environ["DISPLAY"] == ":7"


def test_the_session_manager_names_the_desktop(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    session = {"DISPLAY": ":0", "XAUTHORITY": "/run/user/1000/xauth"}
    monkeypatch.setattr(linux_session, "_session_manager", lambda: session)

    assert linux_session.adopt_desktop(tmp_path)
    assert linux_session.os.environ["DISPLAY"] == ":0"
    assert linux_session.os.environ["XAUTHORITY"] == "/run/user/1000/xauth"


def test_the_only_display_is_used_and_two_are_not_a_guess(tmp_path: Path) -> None:
    assert not linux_session.adopt_desktop(tmp_path)
    (tmp_path / "X1").touch()
    (tmp_path / "X2").touch()
    assert not linux_session.adopt_desktop(tmp_path)
    assert "DISPLAY" not in linux_session.os.environ

    (tmp_path / "X2").unlink()
    assert linux_session.adopt_desktop(tmp_path)
    assert linux_session.os.environ["DISPLAY"] == ":1"


def test_a_missing_display_error_gets_the_fix() -> None:
    error = "Cannot connect to display: display is unset or invalid (check $DISPLAY)"

    assert "env of localdive" in fix_for({"ok": False, "error": error, "code": "error", "fix": ""})
