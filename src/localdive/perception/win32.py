"""Windows on a Windows desktop, read with the Win32 API."""

from __future__ import annotations

import ctypes
import time
from collections.abc import Callable
from ctypes import POINTER, byref, c_void_p, sizeof
from ctypes.wintypes import (
    BOOL,
    DWORD,
    HANDLE,
    HWND,
    INT,
    LONG,
    LPARAM,
    LPCWSTR,
    LPWSTR,
    RECT,
    UINT,
    WCHAR,
    WORD,
)
from functools import cache, cached_property
from pathlib import PureWindowsPath

from localdive.perception.windows import DesktopWindows, Window

# Own library handles: argument types set on ctypes.windll would change them for everybody.
_user32 = ctypes.WinDLL("user32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_dwmapi = ctypes.WinDLL("dwmapi")
_version = ctypes.WinDLL("version")
_advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
_shell32 = ctypes.WinDLL("shell32")
_QUERY_LIMITED, _TOKEN_QUERY, _TOKEN_ELEVATION = 0x1000, 0x0008, 20

_EnumProc = ctypes.WINFUNCTYPE(BOOL, HWND, LPARAM)
_SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}
_APP_FRAME, _APP_CONTENT = "ApplicationFrameWindow", "Windows.UI.Core.CoreWindow"
_EX_TOPMOST, _EX_TRANSPARENT, _EX_TOOL = 0x8, 0x20, 0x80
_EX_APP, _EX_NO_ACTIVATE = 0x40000, 0x8000000
_FRAME_BOUNDS, _CLOAKED = 9, 14


class _MouseInput(ctypes.Structure):
    _fields_ = [
        ("dx", LONG),
        ("dy", LONG),
        ("data", DWORD),
        ("flags", DWORD),
        ("time", DWORD),
        ("extra", ctypes.c_size_t),
    ]


class _Input(ctypes.Structure):
    _fields_ = [("type", DWORD), ("mouse", _MouseInput)]


class _Process(ctypes.Structure):
    _fields_ = [
        ("size", DWORD),
        ("usage", DWORD),
        ("pid", DWORD),
        ("heap", ctypes.c_size_t),
        ("module", DWORD),
        ("threads", DWORD),
        ("parent", DWORD),
        ("priority", LONG),
        ("flags", DWORD),
        ("name", WCHAR * 260),
    ]


for _library, _name, _result, *_arguments in (
    (_user32, "EnumWindows", BOOL, _EnumProc, LPARAM),
    (_user32, "FindWindowExW", HWND, HWND, HWND, LPCWSTR, LPCWSTR),
    (_user32, "GetForegroundWindow", HWND),
    (_user32, "IsWindow", BOOL, HWND),
    (_user32, "SetForegroundWindow", BOOL, HWND),
    (_user32, "GetLastActivePopup", HWND, HWND),
    (_user32, "GetAncestor", HWND, HWND, UINT),
    (_user32, "ShowWindow", BOOL, HWND, INT),
    (_user32, "PostMessageW", BOOL, HWND, UINT, ctypes.c_size_t, ctypes.c_ssize_t),
    (_user32, "IsWindowVisible", BOOL, HWND),
    (_user32, "IsIconic", BOOL, HWND),
    (_user32, "GetWindowLongW", LONG, HWND, INT),
    (_user32, "GetWindowTextW", INT, HWND, LPWSTR, INT),
    (_user32, "GetClassNameW", INT, HWND, LPWSTR, INT),
    (_user32, "GetWindowThreadProcessId", DWORD, HWND, POINTER(DWORD)),
    (_user32, "AttachThreadInput", BOOL, DWORD, DWORD, BOOL),
    (_user32, "SendInput", UINT, UINT, POINTER(_Input), INT),
    (_dwmapi, "DwmGetWindowAttribute", LONG, HWND, DWORD, c_void_p, DWORD),
    (_kernel32, "GetConsoleWindow", HWND),
    (_kernel32, "GetCurrentThreadId", DWORD),
    (_kernel32, "CloseHandle", BOOL, HANDLE),
    (_kernel32, "OpenProcess", HANDLE, DWORD, BOOL, DWORD),
    (_kernel32, "QueryFullProcessImageNameW", BOOL, HANDLE, DWORD, LPWSTR, POINTER(DWORD)),
    (_kernel32, "CreateToolhelp32Snapshot", HANDLE, DWORD, DWORD),
    (_kernel32, "Process32FirstW", BOOL, HANDLE, POINTER(_Process)),
    (_kernel32, "Process32NextW", BOOL, HANDLE, POINTER(_Process)),
    (_advapi32, "OpenProcessToken", BOOL, HANDLE, DWORD, POINTER(HANDLE)),
    (_advapi32, "GetTokenInformation", BOOL, HANDLE, INT, c_void_p, DWORD, POINTER(DWORD)),
    (_shell32, "IsUserAnAdmin", BOOL),
    (_version, "GetFileVersionInfoW", BOOL, LPCWSTR, DWORD, DWORD, c_void_p),
    (_version, "GetFileVersionInfoSizeW", DWORD, LPCWSTR, POINTER(DWORD)),
    (_version, "VerQueryValueW", BOOL, c_void_p, LPCWSTR, POINTER(c_void_p), POINTER(UINT)),
):
    _function = getattr(_library, _name)
    _function.restype, _function.argtypes = _result, _arguments


class Win32Windows(DesktopWindows):
    shells = frozenset({"explorer.exe"})

    def read(self) -> list[tuple[Window, bool]]:
        handles: list[int] = []

        def collect(handle: int, _: int) -> bool:
            handles.append(handle)
            return True

        _user32.EnumWindows(_EnumProc(collect), 0)
        front = _user32.GetForegroundWindow()
        found = []
        for handle in handles:
            style = _user32.GetWindowLongW(handle, -20)
            if not self._listed(handle, style, handle == front):
                continue
            box = _box(handle)
            if box[2] <= 0 or box[3] <= 0:
                continue
            content = handle
            if _class_name(handle) == _APP_FRAME:
                # Store apps live in a window of their own inside a frame of the system.
                content = _user32.FindWindowExW(handle, None, _APP_CONTENT, None) or handle
            pid = _pid(content)
            window = Window(
                id=handle,
                title=_title(handle),
                app=_description(_image(pid)),
                pid=pid,
                box=box,
                focused=handle == front,
                elevated=not _self_elevated() and _runs_elevated(pid),
            )
            found.append((window, bool(style & _EX_TOPMOST)))
        return found

    def activate(self, window: Window) -> bool:
        if _user32.IsIconic(window.id):
            _user32.ShowWindow(window.id, 9)
        target = _user32.GetLastActivePopup(window.id) or window.id
        for join_threads in (False, False, True):
            if _is_front(window.id):
                return True
            # Windows gives the foreground only to the program that sent the last input.
            _user32.SendInput(1, _Input(), sizeof(_Input))
            front_thread = _user32.GetWindowThreadProcessId(_user32.GetForegroundWindow(), None)
            own_thread = _kernel32.GetCurrentThreadId()
            joined = join_threads and _user32.AttachThreadInput(own_thread, front_thread, True)
            _user32.SetForegroundWindow(target)
            if joined:
                _user32.AttachThreadInput(own_thread, front_thread, False)
            deadline = time.monotonic() + 0.4
            while time.monotonic() < deadline and not _is_front(window.id):
                time.sleep(0.02)
        return _is_front(window.id)

    def parent(self, pid: int) -> int:
        return self._parents.get(pid, 0)

    def close(self, window: Window) -> bool:
        if not _user32.PostMessageW(window.id, 0x0010, 0, 0):
            return False
        return self._wait(window.id, lambda handle: not _user32.IsWindow(handle))

    def minimize(self, window: Window) -> bool:
        _user32.ShowWindow(window.id, 6)
        return self._wait(window.id, _user32.IsIconic)

    @staticmethod
    def _wait(handle: int, done: Callable[[int], bool]) -> bool:
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            if done(handle):
                return True
            time.sleep(0.02)
        return bool(done(handle))

    def program(self, pid: int) -> str:
        return PureWindowsPath(_image(pid)).name.lower()

    def extra_launchers(self) -> list[int]:
        # Windows Terminal can show a console without being its parent. It owns the console window.
        console = _kernel32.GetConsoleWindow()
        return [_pid(_user32.GetAncestor(console, 3))] if console else []

    @cached_property
    def _parents(self) -> dict[int, int]:
        parents = {}
        snapshot = _kernel32.CreateToolhelp32Snapshot(2, 0)
        entry = _Process(size=sizeof(_Process))
        more = _kernel32.Process32FirstW(snapshot, entry)
        while more:
            parents[entry.pid] = entry.parent
            more = _kernel32.Process32NextW(snapshot, entry)
        _kernel32.CloseHandle(snapshot)
        return parents

    @staticmethod
    def _listed(handle: int, style: int, front: bool) -> bool:
        if not _user32.IsWindowVisible(handle) or _user32.IsIconic(handle) or _cloaked(handle):
            return False
        if _class_name(handle) in _SHELL_CLASSES:
            return False
        if front or _title(handle) == "localdive":
            return True
        hidden = _EX_TRANSPARENT | _EX_NO_ACTIVATE | _EX_TOOL
        return bool(style & _EX_APP) or not style & hidden


def _is_front(handle: int) -> bool:
    front = _user32.GetForegroundWindow()
    return bool(front) and handle in (front, _user32.GetAncestor(front, 3))


def _box(handle: int) -> tuple[int, int, int, int]:
    """Return the window as it is drawn, without the invisible border around it."""
    rect = RECT()
    _dwmapi.DwmGetWindowAttribute(handle, _FRAME_BOUNDS, byref(rect), sizeof(rect))
    return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top


def _cloaked(handle: int) -> bool:
    """Tell whether the window is hidden by the system, as on another virtual desktop."""
    value = DWORD()
    _dwmapi.DwmGetWindowAttribute(handle, _CLOAKED, byref(value), sizeof(value))
    return bool(value.value)


def _title(handle: int) -> str:
    buffer = ctypes.create_unicode_buffer(512)
    _user32.GetWindowTextW(handle, buffer, len(buffer))
    return buffer.value


def _class_name(handle: int) -> str:
    buffer = ctypes.create_unicode_buffer(256)
    _user32.GetClassNameW(handle, buffer, len(buffer))
    return buffer.value


def _pid(handle: int) -> int:
    pid = DWORD()
    _user32.GetWindowThreadProcessId(handle, byref(pid))
    return pid.value


def _image(pid: int) -> str:
    """Return the path of a process."""
    process = _kernel32.OpenProcess(0x1000, False, pid)
    if not process:
        return ""
    buffer = ctypes.create_unicode_buffer(1024)
    size = DWORD(len(buffer))
    _kernel32.QueryFullProcessImageNameW(process, 0, buffer, byref(size))
    _kernel32.CloseHandle(process)
    return buffer.value


def _runs_elevated(pid: int) -> bool:
    """Whether a process runs as administrator. A standard process may ask this of any process."""
    process = _kernel32.OpenProcess(_QUERY_LIMITED, False, pid)
    if not process:
        return False
    token = HANDLE()
    try:
        if not _advapi32.OpenProcessToken(process, _TOKEN_QUERY, byref(token)):
            return False
        elevated, size = DWORD(), DWORD()
        read = _advapi32.GetTokenInformation(
            token, _TOKEN_ELEVATION, byref(elevated), sizeof(elevated), byref(size)
        )
        return bool(read and elevated.value)
    finally:
        if token:
            _kernel32.CloseHandle(token)
        _kernel32.CloseHandle(process)


@cache
def _self_elevated() -> bool:
    return bool(_shell32.IsUserAnAdmin())


@cache
def _description(path: str) -> str:
    """Return the name a program gives itself, as the task manager shows it, or its file name."""
    stem = PureWindowsPath(path).stem
    size = _version.GetFileVersionInfoSizeW(path, None)
    data = ctypes.create_string_buffer(size)
    value, length = c_void_p(), UINT()
    if not size or not _version.GetFileVersionInfoW(path, 0, size, data):
        return stem
    query = r"\VarFileInfo\Translation"
    if not _version.VerQueryValueW(data, query, byref(value), byref(length)):
        return stem
    language, charset = ctypes.cast(value, POINTER(WORD * 2)).contents
    query = rf"\StringFileInfo\{language:04x}{charset:04x}\FileDescription"
    if not _version.VerQueryValueW(data, query, byref(value), byref(length)):
        return stem
    return (ctypes.wstring_at(value) if length.value else "").strip() or stem
