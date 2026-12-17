"""Tests for cross-platform app launching and Windows Start Menu / alias resolution."""

from __future__ import annotations

from pathlib import Path

import pytest

from localdive.actions.apps import open_target, resolve_windows_app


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

    def missing(target: str) -> None:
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


def test_windows_open_target_passes_urls_and_paths_directly(tmp_path: Path) -> None:
    sample = tmp_path / "notes.txt"
    sample.write_text("hi", encoding="utf-8")
    opened: list[str] = []

    open_target("https://example.com", platform="win32", startfile=opened.append)
    open_target(str(sample), platform="win32", startfile=opened.append)

    assert opened == ["https://example.com", str(sample)]
