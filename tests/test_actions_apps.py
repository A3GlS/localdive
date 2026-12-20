"""Tests for cross-platform app launching and Windows Start Menu / alias resolution."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from localdive.actions.apps import (
    _default_desktop_entry_dirs,
    _default_start_menu_dirs,
    _lookup_app_path_registry,
    open_target,
    resolve_linux_desktop_entry,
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


@pytest.mark.parametrize(
    ("query", "shortcut"),
    [
        ("Калькулятор", "Калькулятор.lnk"),
        ("калькулятор", "Калькулятор.lnk"),
        ("電卓", "電卓.lnk"),
        ("Google-Chrome", "Google Chrome.lnk"),
    ],
)
def test_windows_resolves_unicode_shortcut_names(
    tmp_path: Path, query: str, shortcut: str
) -> None:
    dirs = _make_start_menu(tmp_path, ["Калькулятор.lnk", "電卓.lnk", "Google Chrome.lnk"])
    assert resolve_windows_app(
        query, start_menu_dirs=dirs, app_paths_lookup=lambda _: None, which=lambda _: None
    ) == str(dirs[0] / shortcut)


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


def _write_desktop_entry(directory: Path, filename: str, **keys: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    keys = {"Type": "Application", **keys}
    lines = ["[Desktop Entry]", *(f"{k}={v}" for k, v in keys.items())]
    path = directory / filename
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _linux_which(found: dict[str, str]):
    return lambda name: found.get(name)


def test_linux_open_target_launches_desktop_entry_with_gio(tmp_path: Path) -> None:
    apps = tmp_path / "share" / "applications"
    entry = _write_desktop_entry(
        apps, "code.desktop", Name="Visual Studio Code", Exec="/usr/share/code/code %F"
    )
    launched: list[list[str]] = []

    open_target(
        "visual studio code",
        platform="linux",
        launcher=launched.append,
        which=_linux_which({"gio": "/usr/bin/gio"}),
        desktop_dirs=[apps],
    )

    assert launched == [["/usr/bin/gio", "launch", str(entry)]]


def test_linux_open_target_runs_exec_without_gio(tmp_path: Path) -> None:
    apps = tmp_path / "applications"
    _write_desktop_entry(
        apps,
        "org.mozilla.firefox.desktop",
        Name="Firefox",
        Exec='"/opt/firefox dev/firefox" --name 100%% %u',
    )
    _write_desktop_entry(
        apps,
        "org.gimp.GIMP.desktop",
        Name="GIMP",
        Exec="/usr/bin/flatpak run --branch=stable org.gimp.GIMP %F",
    )
    launched: list[list[str]] = []

    for name in ("Firefox", "gimp"):
        open_target(
            name,
            platform="linux",
            launcher=launched.append,
            which=_linux_which({}),
            desktop_dirs=[apps],
        )

    assert launched == [
        ["/opt/firefox dev/firefox", "--name", "100%"],
        ["/usr/bin/flatpak", "run", "--branch=stable", "org.gimp.GIMP"],
    ]


def test_linux_open_target_prefers_which_and_opens_urls_and_paths(tmp_path: Path) -> None:
    apps = tmp_path / "applications"
    _write_desktop_entry(apps, "firefox.desktop", Name="firefox", Exec="other-firefox")
    sample = tmp_path / "notes.txt"
    sample.write_text("hi", encoding="utf-8")
    launched: list[list[str]] = []

    for target in ("firefox", "https://example.com", str(sample)):
        open_target(
            target,
            platform="linux",
            launcher=launched.append,
            which=_linux_which({"firefox": "/usr/bin/firefox", "gio": "/usr/bin/gio"}),
            desktop_dirs=[apps],
        )

    assert launched == [
        ["/usr/bin/firefox"],
        ["xdg-open", "https://example.com"],
        ["xdg-open", str(sample)],
    ]


def test_linux_open_target_raises_when_no_entry_matches(tmp_path: Path) -> None:
    apps = tmp_path / "applications"
    _write_desktop_entry(apps, "gedit.desktop", Name="Text Editor", Exec="gedit")

    with pytest.raises(FileNotFoundError, match="Cannot find an app"):
        open_target(
            "Visual Studio Code",
            platform="linux",
            launcher=lambda command: None,
            which=_linux_which({"gio": "/usr/bin/gio"}),
            desktop_dirs=[apps, tmp_path / "missing"],
        )


def test_linux_desktop_entries_skip_hidden_and_respect_precedence(tmp_path: Path) -> None:
    user_apps = tmp_path / "home" / "applications"
    system_apps = tmp_path / "usr" / "applications"
    _write_desktop_entry(system_apps, "nodisplay.desktop", Name="Helper", NoDisplay="true")
    _write_desktop_entry(system_apps, "hidden.desktop", Name="Old App", Hidden="true")
    _write_desktop_entry(system_apps, "link.desktop", Name="Docs", Type="Link")
    # The user's copy hides the system entry with the same desktop file ID
    _write_desktop_entry(user_apps, "masked.desktop", Name="Masked", Hidden="true")
    _write_desktop_entry(system_apps, "masked.desktop", Name="Masked", Exec="masked")
    user_editor = _write_desktop_entry(user_apps, "editor.desktop", Name="Editor", Exec="mine")
    _write_desktop_entry(system_apps, "editor.desktop", Name="Editor", Exec="system")
    # An entry in a subdirectory has an ID such as kde-konsole.desktop
    konsole = _write_desktop_entry(system_apps / "kde", "konsole.desktop", Name="Konsole")
    dirs = [user_apps, system_apps]

    for name in ("Helper", "Old App", "Docs", "Masked", ""):
        assert resolve_linux_desktop_entry(name, dirs=dirs) is None
    assert resolve_linux_desktop_entry("EDITOR", dirs=dirs) == user_editor
    assert resolve_linux_desktop_entry("konsole", dirs=dirs) == konsole


def test_linux_desktop_entries_match_translated_names(tmp_path: Path) -> None:
    apps = tmp_path / "applications"
    calculator = _write_desktop_entry(
        apps,
        "calculator.desktop",
        Name="Calculator",
        Exec="calculator",
        **{"Name[de]": "Taschenrechner", "Name[tr]": "Hesap Makinesi"},
    )
    # This entry sorts first, but its match is only a translated name, so the
    # entry whose plain Name matches below should still win.
    _write_desktop_entry(
        apps,
        "a-other.desktop",
        Name="Other",
        Exec="other",
        **{"Name[de]": "Rechner"},
    )
    plain = _write_desktop_entry(apps, "z-rechner.desktop", Name="Rechner", Exec="rechner")
    _write_desktop_entry(
        apps,
        "secret.desktop",
        Name="Secret",
        Hidden="true",
        **{"Name[de]": "Geheim"},
    )

    for name in ("Calculator", "taschenrechner", "HESAP MAKINESI"):
        assert resolve_linux_desktop_entry(name, dirs=[apps]) == calculator
    assert resolve_linux_desktop_entry("rechner", dirs=[apps]) == plain
    assert resolve_linux_desktop_entry("Geheim", dirs=[apps]) is None


def test_linux_desktop_entry_dirs_follow_xdg_variables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_DATA_DIRS", "/opt/share:/usr/share")
    assert _default_desktop_entry_dirs() == (
        tmp_path / "data" / "applications",
        Path("/opt/share/applications"),
        Path("/usr/share/applications"),
    )

    entry = _write_desktop_entry(tmp_path / "data" / "applications", "app.desktop", Name="App")
    launched: list[list[str]] = []
    open_target(
        "App",
        platform="linux",
        launcher=launched.append,
        which=_linux_which({"gio": "gio"}),
    )
    assert launched == [["gio", "launch", str(entry)]]

    monkeypatch.delenv("XDG_DATA_HOME")
    monkeypatch.delenv("XDG_DATA_DIRS")
    assert _default_desktop_entry_dirs() == (
        Path.home() / ".local" / "share" / "applications",
        Path("/usr/local/share/applications"),
        Path("/usr/share/applications"),
    )
