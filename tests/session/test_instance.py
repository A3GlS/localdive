from __future__ import annotations

import os
import stat
import threading
from pathlib import Path

from localdive.session import instance
from localdive.session.instance import InstanceControl, notify_instance


def wait_for(event: threading.Event, timeout: float = 1.0) -> bool:
    return event.wait(timeout)


def test_second_instance_shows_the_first_and_exits(tmp_path: Path) -> None:
    shown = threading.Event()
    first = InstanceControl(tmp_path)
    second = InstanceControl(tmp_path)
    assert first.start(on_show=shown.set, on_stop=lambda: None) is True
    try:
        assert second.start(on_show=lambda: None, on_stop=lambda: None) is False
        assert wait_for(shown)
        # Windows relies on the current user's LocalAppData ACL instead of POSIX mode bits.
        if os.name == "posix":
            assert stat.S_IMODE((tmp_path / "instance.lock").stat().st_mode) == 0o600
    finally:
        second.close()
        first.close()

    assert not (tmp_path / "instance.lock").exists()


def test_stop_command_reaches_the_running_instance(tmp_path: Path) -> None:
    stopped = threading.Event()
    control = InstanceControl(tmp_path)
    assert control.start(on_show=lambda: None, on_stop=stopped.set) is True
    try:
        assert notify_instance("stop", directory=tmp_path) is True
        assert wait_for(stopped)
    finally:
        control.close()


def test_dead_instance_file_is_replaced(tmp_path: Path) -> None:
    path = tmp_path / "instance.lock"
    path.write_text('{"pid":999999999,"port":1,"token":"stale"}', encoding="utf-8")
    path.chmod(0o600)
    control = InstanceControl(tmp_path)

    assert control.start(on_show=lambda: None, on_stop=lambda: None) is True
    try:
        assert notify_instance("show", directory=tmp_path) is True
    finally:
        control.close()


def test_unknown_instance_command_is_rejected(tmp_path: Path) -> None:
    control = InstanceControl(tmp_path)
    assert control.start(on_show=lambda: None, on_stop=lambda: None) is True
    try:
        assert notify_instance("delete", directory=tmp_path) is False
    finally:
        control.close()


def test_unqueryable_pid_is_treated_as_dead(monkeypatch) -> None:
    def fail_kill(pid: int, signal: int) -> None:
        raise OSError(87, "The parameter is incorrect")

    monkeypatch.setattr(instance.os, "kill", fail_kill)

    assert instance._pid_is_alive(999999999) is False
