"""Tests for cross-platform app launching and Windows Start Menu / alias resolution."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from localdive.actions.apps import (
    _default_start_menu_dirs,
    _lookup_app_path_registry,
    open_target,
    resolve_windows_app,
)


def _make_start_menu(tmp_path: Path, names: list[str]) -> list[Path]:
    root = tmp_path / "Start Menu" / "Programs"
    for rel in names:
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"")
    return [root]


def test_windows_resolves_start_menu_shortcuts_and_aliases(tmp_path: Path) -> None:
    dirs = _make_start_menu(
        tmp_path,
        [
            "Steam/Steam.lnk",
            "Steam/Uninstall Steam.lnk",
            "Visual Studio Code/Visual Studio Code.lnk",
            "Google Chrome.lnk",
            "Tools/Codec Tweak Tool.lnk",
            "Media/Shutter Encoder.lnk",
            "Media/Shutter Encoder entfernen.lnk",
            "LibreOffice/LibreOffice Calc.lnk",
        ],
    )

    def fake_which(name: str) -> str | None:
        return r"C:\Windows\System32\calc.exe" if name.lower() == "calc.exe" else None

    def resolve(query: str) -> str | None:
        return resolve_windows_app(
            query,
            start_menu_dirs=dirs,
            app_paths_lookup=lambda _: None,
            which=fake_which,
        )

    assert (resolve("Steam") or "").endswith("Steam.lnk")
    assert (resolve("vs Code") or "").endswith("Visual Studio Code.lnk")
    assert (resolve("Chrome") or "").endswith("Google Chrome.lnk")
    assert (resolve("Shutter Encoder") or "").endswith("Shutter Encoder.lnk")

    # Whole-token matching prevents "code" from matching "Codec Tweak Tool.lnk".
    assert (resolve("code") or "").endswith("Visual Studio Code.lnk")

    # Explicit executable aliases beat fuzzy Start Menu matches like "LibreOffice Calc.lnk".
    assert resolve("Calculator") == r"C:\Windows\System32\calc.exe"
    assert resolve("Taschenrechner") == r"C:\Windows\System32\calc.exe"
    assert resolve("calc") == r"C:\Windows\System32\calc.exe"

    # Exact Start Menu match still launches LibreOffice Calc when asked by name.
    assert (resolve("LibreOffice Calc") or "").endswith("LibreOffice Calc.lnk")

    # Built-in Windows URI schemes resolve directly.
    assert resolve("Settings") == "ms-settings:"
    assert resolve("Einstellungen") == "ms-settings:"


def test_windows_open_target_falls_back_to_start_menu_and_app_paths(tmp_path: Path) -> None:
    dirs = _make_start_menu(tmp_path, ["Steam/Steam.lnk"])
    opened: list[str] = []

    def fake_startfile(target: str) -> None:
        if target in {"Steam", "Firefox"}:
            raise FileNotFoundError(target)
        opened.append(target)

    open_target(
        "Steam",
        platform="win32",
        startfile=fake_startfile,
        start_menu_dirs=dirs,
        app_paths_lookup=lambda _: None,
        which=lambda _: None,
    )
    assert len(opened) == 1
    assert opened[0].endswith("Steam.lnk")

    def fake_registry(exe: str) -> str | None:
        if exe.lower() == "firefox.exe":
            return r"C:\Program Files\Mozilla Firefox\firefox.exe"
        return None

    open_target(
        "Firefox",
        platform="win32",
        startfile=fake_startfile,
        start_menu_dirs=[],
        app_paths_lookup=fake_registry,
        which=lambda _: None,
    )
    assert opened[-1] == r"C:\Program Files\Mozilla Firefox\firefox.exe"


def test_windows_open_target_raises_when_app_missing(tmp_path: Path) -> None:
    dirs = _make_start_menu(tmp_path, ["Steam/Steam.lnk"])
    calls: list[str] = []

    def missing(target: str) -> None:
        calls.append(target)
        raise FileNotFoundError(target)

    with pytest.raises(FileNotFoundError):
        open_target(
            "NoSuchAppAtAll",
            platform="win32",
            startfile=missing,
            start_menu_dirs=dirs,
            app_paths_lookup=lambda _: None,
            which=lambda _: None,
        )
    assert calls == ["NoSuchAppAtAll"]


def test_windows_excludes_uninstaller_shortcuts(tmp_path: Path) -> None:
    both_dirs = _make_start_menu(
        tmp_path / "both",
        ["Steam/Uninstall Steam.lnk", "Steam/Steam.lnk"],
    )
    resolved = resolve_windows_app(
        "Steam",
        start_menu_dirs=both_dirs,
        app_paths_lookup=lambda _: None,
        which=lambda _: None,
    )
    assert resolved is not None
    assert Path(resolved).name == "Steam.lnk"

    only_uninstall_dirs = _make_start_menu(
        tmp_path / "uninstall_only",
        ["Steam/Uninstall Steam.lnk"],
    )
    assert (
        resolve_windows_app(
            "Steam",
            start_menu_dirs=only_uninstall_dirs,
            app_paths_lookup=lambda _: None,
            which=lambda _: None,
        )
        is None
    )


def test_windows_resolves_unaliased_app_via_app_paths_and_which() -> None:
    seen_reg: list[str] = []

    def fake_reg(exe: str) -> str | None:
        seen_reg.append(exe)
        return r"C:\Program Files\VideoLAN\VLC\vlc.exe" if exe.lower() == "vlc.exe" else None

    assert (
        resolve_windows_app(
            "vlc",
            start_menu_dirs=[],
            app_paths_lookup=fake_reg,
            which=lambda _: None,
        )
        == r"C:\Program Files\VideoLAN\VLC\vlc.exe"
    )
    assert "vlc.exe" in seen_reg

    seen_which: list[str] = []

    def fake_which(name: str) -> str | None:
        seen_which.append(name)
        return r"C:\Tools\vlc.exe" if name.lower() == "vlc.exe" else None

    assert (
        resolve_windows_app(
            "vlc",
            start_menu_dirs=[],
            app_paths_lookup=lambda _: None,
            which=fake_which,
        )
        == r"C:\Tools\vlc.exe"
    )
    assert "vlc.exe" in seen_which


def test_windows_registry_and_start_menu_dir_helpers_cross_platform(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import sys

    # 1. _default_start_menu_dirs reads ProgramData and APPDATA.
    prog_data = tmp_path / "ProgramData"
    appdata = tmp_path / "AppData"
    dir_a = prog_data / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    dir_b = appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs"
    dir_a.mkdir(parents=True)
    dir_b.mkdir(parents=True)
    monkeypatch.setenv("ProgramData", str(prog_data))
    monkeypatch.setenv("APPDATA", str(appdata))
    assert _default_start_menu_dirs() == (dir_a, dir_b)

    # 2. _lookup_app_path_registry exercises HKCU/HKLM precedence, stale fallback, quote
    #    stripping, and rejection of values containing CLI arguments or missing paths.
    hkcu_exe = tmp_path / "user_vlc.exe"
    hklm_exe = tmp_path / "machine_vlc.exe"
    hkcu_exe.write_bytes(b"")
    hklm_exe.write_bytes(b"")

    hkcu_hive, hklm_hive = object(), object()
    store: dict[tuple[object, str], str] = {}

    class _FakeKey:
        def __init__(self, value: str) -> None:
            self.value = value

        def __enter__(self) -> _FakeKey:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    def fake_open_key(hive: object, subkey: str) -> _FakeKey:
        if (hive, subkey) not in store:
            raise FileNotFoundError(subkey)
        return _FakeKey(store[(hive, subkey)])

    def fake_query_value(key: _FakeKey, name: str) -> tuple[str, int]:
        assert name == ""
        return key.value, 1

    fake_winreg = SimpleNamespace(
        HKEY_CURRENT_USER=hkcu_hive,
        HKEY_LOCAL_MACHINE=hklm_hive,
        OpenKey=fake_open_key,
        QueryValueEx=fake_query_value,
    )
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setitem(sys.modules, "winreg", fake_winreg)

    subkey = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\vlc.exe"

    # HKCU wins over HKLM and surrounding quotes are stripped.
    store[(hkcu_hive, subkey)] = f'"{hkcu_exe}"'
    store[(hklm_hive, subkey)] = f'"{hklm_exe}"'
    assert _lookup_app_path_registry("vlc.exe") == str(hkcu_exe)

    # Stale HKCU falls through to HKLM.
    store[(hkcu_hive, subkey)] = str(tmp_path / "deleted_vlc.exe")
    assert _lookup_app_path_registry("vlc.exe") == str(hklm_exe)

    # Values with arguments or missing files are ignored.
    store[(hkcu_hive, subkey)] = f'"{hkcu_exe}" --fullscreen'
    store[(hklm_hive, subkey)] = f"{hklm_exe} --quiet"
    assert _lookup_app_path_registry("vlc.exe") is None

    store[(hkcu_hive, subkey)] = str(tmp_path / "missing_a.exe")
    store[(hklm_hive, subkey)] = str(tmp_path / "missing_b.exe")
    assert _lookup_app_path_registry("vlc.exe") is None


def test_windows_open_target_passes_urls_and_paths_directly(tmp_path: Path) -> None:
    sample = tmp_path / "notes.txt"
    sample.write_text("hi", encoding="utf-8")
    opened: list[str] = []

    open_target("https://example.com", platform="win32", startfile=opened.append)
    open_target(str(sample), platform="win32", startfile=opened.append)

    assert opened == ["https://example.com", str(sample)]
