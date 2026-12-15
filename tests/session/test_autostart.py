from __future__ import annotations

import plistlib
from pathlib import Path

from localdive.session.autostart import AutostartManager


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
