import os
import re
import shlex
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterable
from pathlib import Path
from urllib.parse import urlparse

_NON_WORD = re.compile(r"[\W_]+")
# A field code in the Exec key of a desktop entry, such as %U, or %% for a literal %
_EXEC_FIELD_CODE = re.compile(r"%(.)")
_SKIP_SHORTCUT_TOKENS = frozenset(
    {
        "uninstall",
        "entfernen",
        "deinstall",
        "deinstallieren",
        "remove",
        "readme",
        "help",
        "manual",
        "documentation",
        "license",
        "changelog",
    }
)
# Common spoken names (English and German) mapped to candidate Start Menu names,
# executables, or Windows URI protocols.
_WIN_ALIASES: dict[str, tuple[str, ...]] = {
    "calculator": ("calc.exe", "calculator"),
    "calc": ("calc.exe", "calculator"),
    "rechner": ("calc.exe", "rechner", "calculator"),
    "taschenrechner": ("calc.exe", "rechner", "calculator"),
    "notepad": ("notepad.exe", "notepad"),
    "editor": ("notepad.exe", "editor"),
    "paint": ("mspaint.exe", "paint"),
    "file explorer": ("explorer.exe",),
    "windows explorer": ("explorer.exe",),
    "explorer": ("explorer.exe",),
    "datei explorer": ("explorer.exe",),
    "task manager": ("taskmgr.exe",),
    "taskmanager": ("taskmgr.exe",),
    "command prompt": ("cmd.exe",),
    "eingabeaufforderung": ("cmd.exe",),
    "cmd": ("cmd.exe",),
    "powershell": ("powershell.exe",),
    "windows powershell": ("powershell.exe",),
    "terminal": ("windows terminal", "wt.exe"),
    "windows terminal": ("windows terminal", "wt.exe"),
    "settings": ("ms-settings:",),
    "windows settings": ("ms-settings:",),
    "einstellungen": ("ms-settings:",),
    "vs code": ("visual studio code", "code"),
    "vscode": ("visual studio code", "code"),
    "visual studio code": ("visual studio code", "code"),
    "chrome": ("google chrome", "chrome.exe"),
    "google chrome": ("google chrome", "chrome.exe"),
    "edge": ("microsoft edge", "msedge.exe"),
    "microsoft edge": ("microsoft edge", "msedge.exe"),
    "firefox": ("firefox", "mozilla firefox", "firefox.exe"),
    "word": ("word", "microsoft word", "winword.exe"),
    "excel": ("excel", "microsoft excel", "excel.exe"),
    "powerpoint": ("powerpoint", "microsoft powerpoint", "powerpnt.exe"),
}


def _launch(command: list[str]) -> int | None:
    if command[:2] == ["open", "-a"]:
        # `open -a` exits non-zero at once when the app is missing, so wait for it.
        completed = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            check=False,
        )
        return completed.returncode
    subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    return None


def _normalize(text: str) -> str:
    return " ".join(_NON_WORD.sub(" ", text.casefold()).split())


def _default_start_menu_dirs() -> tuple[Path, ...]:
    dirs: list[Path] = []
    for env_var in ("ProgramData", "APPDATA"):
        root = os.environ.get(env_var)
        if root:
            candidate = Path(root) / "Microsoft" / "Windows" / "Start Menu" / "Programs"
            if candidate.is_dir():
                dirs.append(candidate)
    return tuple(dirs)


def _collect_start_menu_shortcuts(
    dirs: Iterable[Path], *, allow_skip_tokens: bool
) -> list[tuple[str, set[str], Path]]:
    shortcuts: list[tuple[str, set[str], Path]] = []
    for root in dirs:
        if not root.is_dir():
            continue
        for dirpath, _dirnames, filenames in os.walk(root):
            for filename in filenames:
                if not filename.lower().endswith(".lnk"):
                    continue
                path = Path(dirpath) / filename
                stem = _normalize(path.stem)
                if not stem:
                    continue
                tokens = set(stem.split())
                if not allow_skip_tokens and (tokens & _SKIP_SHORTCUT_TOKENS):
                    continue
                shortcuts.append((stem, tokens, path))
    return shortcuts


def _match_start_menu_shortcut(
    queries: Iterable[str],
    shortcuts: list[tuple[str, set[str], Path]],
    *,
    exact_only: bool,
) -> str | None:
    normalized_queries = [q for q in (_normalize(item) for item in queries) if q]
    if not normalized_queries:
        return None
    for query in normalized_queries:
        for stem, _tokens, path in shortcuts:
            if stem == query:
                return str(path)
    if exact_only:
        return None
    matches: list[tuple[int, int, str]] = []
    for q_idx, query in enumerate(normalized_queries):
        q_tokens = set(query.split())
        for _stem, tokens, path in shortcuts:
            if q_tokens <= tokens:
                matches.append((q_idx, len(tokens), str(path)))
    if matches:
        matches.sort(key=lambda item: (item[0], item[1], len(item[2]), item[2].lower()))
        return matches[0][2]
    return None


def _default_desktop_entry_dirs() -> tuple[Path, ...]:
    """Return the XDG application directories, the most important first."""
    data_home = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    data_dirs = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    roots = [data_home, *data_dirs.split(":")]
    return tuple(Path(root) / "applications" for root in roots if root)


def _read_desktop_entry(path: Path) -> dict[str, str]:
    """Return the keys of the [Desktop Entry] group of a .desktop file."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return {}
    entry: dict[str, str] = {}
    in_group = False
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            in_group = line == "[Desktop Entry]"
            continue
        if in_group and "=" in line:
            key, value = line.split("=", 1)
            entry.setdefault(key.strip(), value.strip())
    return entry


def resolve_linux_desktop_entry(name: str, *, dirs: Iterable[Path] | None = None) -> Path | None:
    """Find the .desktop file whose Name matches ``name``, ignoring case.

    Translated names such as Name[de] match too, because those are the names a
    desktop in that language shows. A plain Name match wins over a translated
    one when two entries fit. Entries with NoDisplay=true or Hidden=true are
    skipped. As in the XDG spec, an entry hides the entries with the same
    desktop file ID in later directories, so a user's own copy, even a hidden
    one, wins over the system's.
    """
    wanted = name.strip().casefold()
    if not wanted:
        return None
    seen_ids: set[str] = set()
    translated_match: Path | None = None
    for root in _default_desktop_entry_dirs() if dirs is None else dirs:
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*.desktop")):
            file_id = path.relative_to(root).as_posix().replace("/", "-")
            if file_id in seen_ids:
                continue
            seen_ids.add(file_id)
            entry = _read_desktop_entry(path)
            if entry.get("Type", "Application") != "Application":
                continue
            if entry.get("NoDisplay") == "true" or entry.get("Hidden") == "true":
                continue
            if entry.get("Name", "").casefold() == wanted:
                return path
            if translated_match is None and any(
                key.startswith("Name[") and key.endswith("]") and value.casefold() == wanted
                for key, value in entry.items()
            ):
                translated_match = path
    return translated_match


def _desktop_entry_command(path: Path) -> list[str] | None:
    """Return the Exec command of a desktop entry without its field codes."""
    exec_line = _read_desktop_entry(path).get("Exec", "")
    exec_line = _EXEC_FIELD_CODE.sub(lambda m: "%" if m.group(1) == "%" else "", exec_line)
    try:
        command = shlex.split(exec_line)
    except ValueError:
        return None
    return command or None


def _lookup_app_path_registry(exe_name: str) -> str | None:
    if sys.platform != "win32":
        return None
    import winreg

    subkey = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe_name}"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, subkey) as key:
                value, _ = winreg.QueryValueEx(key, "")
                if isinstance(value, str) and value.strip():
                    cleaned = value.strip().strip('"')
                    if Path(cleaned).is_file():
                        return cleaned
        except OSError:
            continue
    return None


def _resolve_executables(
    executables: Iterable[str],
    *,
    app_paths_lookup: Callable[[str], str | None],
    which: Callable[[str], str | None],
) -> str | None:
    seen: set[str] = set()
    for exe in executables:
        key = exe.lower()
        if key in seen:
            continue
        seen.add(key)
        if key.endswith(".exe"):
            reg_path = app_paths_lookup(exe)
            if reg_path:
                return reg_path
        found = which(exe)
        if found:
            return found
    return None


def resolve_windows_app(
    what: str,
    *,
    start_menu_dirs: Iterable[Path] | None = None,
    app_paths_lookup: Callable[[str], str | None] = _lookup_app_path_registry,
    which: Callable[[str], str | None] | None = None,
) -> str | None:
    """Resolve a spoken Windows app name to a Start Menu shortcut, URI, or executable path."""
    find_exe = shutil.which if which is None else which
    norm = _normalize(what)
    if not norm:
        return None
    alias_entries = _WIN_ALIASES.get(norm, ())
    candidates = [what.strip(), *alias_entries]

    # 1. Windows URI schemes (e.g. ms-settings:).
    for candidate in candidates:
        if candidate.endswith(":") and " " not in candidate:
            return candidate

    name_queries = [c for c in candidates if not c.lower().endswith(".exe") and not c.endswith(":")]
    asks_skip = any(set(_normalize(q).split()) & _SKIP_SHORTCUT_TOKENS for q in name_queries)
    dirs = _default_start_menu_dirs() if start_menu_dirs is None else start_menu_dirs
    shortcuts = _collect_start_menu_shortcuts(dirs, allow_skip_tokens=asks_skip)

    # 2. Exact Start Menu shortcut match (launches GUI apps cleanly with no console flash).
    exact = _match_start_menu_shortcut(name_queries, shortcuts, exact_only=True)
    if exact is not None:
        return exact

    # 3. Explicit executable aliases (e.g. "calc" / "Calculator" -> calc.exe before fuzzy
    #    Start Menu matches like "LibreOffice Calc.lnk").
    explicit_exes = [c for c in alias_entries if c.lower().endswith(".exe")]
    resolved_exe = _resolve_executables(
        explicit_exes, app_paths_lookup=app_paths_lookup, which=find_exe
    )
    if resolved_exe is not None:
        return resolved_exe

    # 4. Whole-token Start Menu match (so "code" never matches "Codec Tweak Tool.lnk").
    fuzzy = _match_start_menu_shortcut(name_queries, shortcuts, exact_only=False)
    if fuzzy is not None:
        return fuzzy

    # 5. Direct App Paths / PATH lookup for raw command or alias names.
    fallback_exes: list[str] = []
    for candidate in candidates:
        if candidate.endswith(":"):
            continue
        fallback_exes.append(candidate)
        if not candidate.lower().endswith(".exe") and " " not in candidate:
            fallback_exes.append(f"{candidate}.exe")
    return _resolve_executables(
        fallback_exes, app_paths_lookup=app_paths_lookup, which=find_exe
    )


def open_target(
    what: str,
    *,
    platform: str | None = None,
    launcher: Callable[[list[str]], int | None] = _launch,
    startfile: Callable[[str], None] | None = None,
    start_menu_dirs: Iterable[Path] | None = None,
    app_paths_lookup: Callable[[str], str | None] = _lookup_app_path_registry,
    which: Callable[[str], str | None] | None = None,
    desktop_dirs: Iterable[Path] | None = None,
) -> None:
    if not what.strip():
        raise ValueError("An app, URL or path is required")
    platform = platform or sys.platform
    find_exe = shutil.which if which is None else which
    parsed = urlparse(what)
    is_url = parsed.scheme.lower() in {"http", "https", "mailto"} and bool(
        parsed.netloc or parsed.path
    )
    path = Path(what).expanduser()
    is_path = path.exists()

    if platform == "win32":
        opener = startfile if startfile is not None else os.startfile
        if is_url or is_path:
            opener(str(path) if is_path else what)
            return
        try:
            opener(what)
            return
        except FileNotFoundError:
            resolved = resolve_windows_app(
                what,
                start_menu_dirs=start_menu_dirs,
                app_paths_lookup=app_paths_lookup,
                which=find_exe,
            )
            if resolved is None:
                raise
            opener(resolved)
            return
    if platform == "darwin":
        if is_url or is_path:
            launcher(["open", str(path) if is_path else what])
        else:
            # A launcher that returns a non-zero exit code means macOS could not find the app.
            if launcher(["open", "-a", what]):
                raise FileNotFoundError(f"Cannot find an app, URL or path named {what}")
        return
    if is_url or is_path:
        launcher(["xdg-open", str(path) if is_path else what])
        return
    executable = find_exe(what)
    if executable is not None:
        launcher([executable])
        return
    # Apps register display names such as "Visual Studio Code" in desktop entries
    entry = resolve_linux_desktop_entry(what, dirs=desktop_dirs)
    if entry is not None:
        gio = find_exe("gio")
        command = [gio, "launch", str(entry)] if gio else _desktop_entry_command(entry)
        if command:
            launcher(command)
            return
    raise FileNotFoundError(f"Cannot find an app, URL or path named {what}")
