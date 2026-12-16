from __future__ import annotations

import plistlib
import sys
from pathlib import Path

import pytest

from localdive.session.autostart import AutostartManager


@pytest.fixture(autouse=True)
def no_xdg_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)


def test_linux_autostart_round_trip_uses_xdg_file(tmp_path: Path) -> None:
    manager = AutostartManager(
        platform="linux",
        home=tmp_path,
        command=["/opt/localdive", "up"],
    )

    path = manager.enable()

    assert path == tmp_path / ".config" / "autostart" / "localdive.desktop"
    assert "Exec=/opt/localdive up" in path.read_text(encoding="utf-8")
    assert manager.status() is True
    manager.disable()
    assert manager.status() is False


def test_linux_autostart_quotes_an_executable_path_with_spaces(tmp_path: Path) -> None:
    manager = AutostartManager(
        platform="linux",
        home=tmp_path,
        command=["/opt/Local Dive/localdive", "up"],
    )

    path = manager.enable()

    assert path is not None
    assert 'Exec="/opt/Local Dive/localdive" up' in path.read_text(encoding="utf-8")


def test_linux_autostart_follows_the_configured_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "settings"))
    manager = AutostartManager(platform="linux", home=tmp_path, command=["localdive", "up"])
    assert manager.enable() == tmp_path / "settings" / "autostart" / "localdive.desktop"


@pytest.mark.parametrize(
    "line", ["Hidden=true", "X-GNOME-Autostart-enabled=false"], ids=["hidden", "gnome"]
)
def test_linux_autostart_switched_off_by_the_desktop_counts_as_off(
    tmp_path: Path, line: str
) -> None:
    manager = AutostartManager(platform="linux", home=tmp_path, command=["localdive", "up"])
    path = manager.enable()
    assert path is not None
    text = path.read_text(encoding="utf-8").replace("X-GNOME-Autostart-enabled=true", line)
    path.write_text(text, encoding="utf-8")
    assert manager.status() is False


def test_the_login_start_runs_this_python_without_a_console_window(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Launchers like npx or uvx are not on PATH at login, or point into a cache."""
    python = tmp_path / "Local Dive" / "python.exe"
    python.parent.mkdir()
    python.touch()
    monkeypatch.setattr(sys, "executable", str(python))
    assert AutostartManager(platform="linux").command == [str(python), "-m", "localdive", "up"]
    assert AutostartManager(platform="win32").command[0] == str(python)
    python.with_name("pythonw.exe").touch()
    assert AutostartManager(platform="win32").command[0] == str(python.with_name("pythonw.exe"))


def test_refresh_updates_an_enabled_start_and_enables_nothing(tmp_path: Path) -> None:
    """An update can move the Python environment that the entry starts."""
    old = AutostartManager(platform="linux", home=tmp_path, command=["/old/python", "up"])
    new = AutostartManager(platform="linux", home=tmp_path, command=["/new/python", "up"])
    new.refresh()
    assert new.status() is False
    path = old.enable()
    assert path is not None
    new.refresh()
    assert "Exec=/new/python up" in path.read_text(encoding="utf-8")


def test_macos_autostart_round_trip_uses_launch_agent(tmp_path: Path) -> None:
    manager = AutostartManager(
        platform="darwin",
        home=tmp_path,
        command=["/Applications/localdive", "up"],
    )

    path = manager.enable()
    with path.open("rb") as handle:
        payload = plistlib.load(handle)

    assert path.parent == tmp_path / "Library" / "LaunchAgents"
    assert payload["Label"] == "com.eschatialabs.localdive"
    assert payload["ProgramArguments"] == ["/Applications/localdive", "up"]
    assert payload["RunAtLoad"] is True
    assert payload["ProcessType"] == "Interactive"  # launchd slows every other kind down
    manager.disable()
    assert manager.status() is False


class FakeRegistryKey:
    def __init__(self, registry: FakeRegistry) -> None:
        self.registry = registry

    def __enter__(self) -> FakeRegistryKey:
        return self

    def __exit__(self, *args: object) -> None:
        pass


class FakeRegistry:
    HKEY_CURRENT_USER = object()
    KEY_READ = 1
    KEY_SET_VALUE = 2
    REG_SZ = 1

    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def CreateKeyEx(self, root: object, path: str, reserved: int, access: int) -> FakeRegistryKey:
        return FakeRegistryKey(self)

    def OpenKey(self, root: object, path: str, reserved: int, access: int) -> FakeRegistryKey:
        return FakeRegistryKey(self)

    def SetValueEx(
        self,
        key: FakeRegistryKey,
        name: str,
        reserved: int,
        kind: int,
        value: str,
    ) -> None:
        self.values[name] = value

    def QueryValueEx(self, key: FakeRegistryKey, name: str) -> tuple[str, int]:
        if name not in self.values:
            raise FileNotFoundError(name)
        return self.values[name], self.REG_SZ

    def DeleteValue(self, key: FakeRegistryKey, name: str) -> None:
        if name not in self.values:
            raise FileNotFoundError(name)
        del self.values[name]


def test_windows_autostart_round_trip_uses_current_user_run_key(tmp_path: Path) -> None:
    registry = FakeRegistry()
    manager = AutostartManager(
        platform="win32",
        home=tmp_path,
        command=[r"C:\Program Files\localdive.exe", "up"],
        registry=registry,
    )

    assert manager.enable() is None
    assert registry.values["localdive"] == '"C:\\Program Files\\localdive.exe" up'
    assert manager.status() is True
    manager.disable()
    assert manager.status() is False
