"""The apps a task runs in. Every world can start, tell its true state, and stop."""

import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from tasks import Task

HERE = Path(__file__).parent
MAC = sys.platform == "darwin"
WINDOWS = sys.platform == "win32"


class NotReady(RuntimeError):
    """The test could not prepare the desktop. This is a broken test, not a localdive failure."""


def wait_for(check: Callable[[], Any], seconds: float, what: str) -> Any:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        with contextlib.suppress(Exception):
            if value := check():
                return value
        time.sleep(0.2)
    raise NotReady(what)


def spawn(command: list[str], **options: Any) -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **options
    )


def end(process: subprocess.Popen[bytes] | None) -> None:
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(5)


class PracticeWindow:
    def __init__(self, name: str, folder: Path) -> None:
        self.file = folder / f"{name}.json"
        self.process: subprocess.Popen[bytes] | None = None

    def open(self, *options: str) -> None:
        self.file.unlink(missing_ok=True)
        self.process = spawn(
            [sys.executable, str(HERE / "practice_app.py"), str(self.file), "--follow", *options],
            stdin=subprocess.PIPE,
        )
        wait_for(self.file.exists, 40, "the practice app did not start")

    def read(self) -> dict[str, Any]:
        for _ in range(20):
            try:
                return dict(json.loads(self.file.read_text(encoding="utf-8")))
            except (PermissionError, ValueError):
                time.sleep(0.02)
        raise NotReady("the practice app state cannot be read")


class World:
    """Base: an empty desktop."""

    env: dict[str, str] = {}

    def __init__(self, task: Task, folder: Path) -> None:
        self.task = task
        self.folder = folder

    def start(self) -> None: ...

    def state(self) -> dict[str, Any]:
        return {}

    def others(self) -> dict[str, Any]:
        """Return the state of windows that the request does not mean."""
        return {}

    def say(self) -> str:
        return self.task.say

    def stop(self) -> None: ...


class Practice(World):
    def __init__(self, task: Task, folder: Path) -> None:
        super().__init__(task, folder)
        self.window = PracticeWindow("practice", folder)
        self.other: PracticeWindow | None = None

    def _open(self) -> None:
        task = self.task
        options = ["--screen", task.screen, "--lang", task.lang, "--title", task.title]
        for value in task.start:
            options += ["--set", value]
        self.window.open(*options)

    def _open_other(self) -> None:
        self.other = PracticeWindow("other", self.folder)
        self.other.open("--screen", "appearance", "--title", "Other App", "--at", "60,60")

    def start(self) -> None:
        if self.task.world == "two windows":
            self._open_other()
        self._open()
        if self.task.world == "behind":
            self._open_other()
            wait_for(
                lambda: not self.window.read()["active"], 5, "the other window is not in front"
            )
        else:
            wait_for(lambda: self.window.read()["active"], 10, "the practice app is not in front")

    def state(self) -> dict[str, Any]:
        return self.window.read()

    def others(self) -> dict[str, Any]:
        return self.other.read() if self.other else {}

    def stop(self) -> None:
        end(self.window.process)
        if self.other:
            end(self.other.process)


def _ax_texts(pid: int) -> list[str]:
    """Read every static text of a macOS app."""
    from ApplicationServices import (
        AXUIElementCopyAttributeValue,
        AXUIElementCreateApplication,
    )

    texts: list[str] = []

    def walk(node: Any, depth: int) -> None:
        if depth > 12:
            return
        _, role = AXUIElementCopyAttributeValue(node, "AXRole", None)
        if role == "AXStaticText":
            _, value = AXUIElementCopyAttributeValue(node, "AXValue", None)
            texts.append(str(value))
        _, children = AXUIElementCopyAttributeValue(node, "AXChildren", None)
        for child in children or ():
            walk(child, depth + 1)

    walk(AXUIElementCreateApplication(pid), 0)
    return texts


def _pids(name: str) -> list[int]:
    if WINDOWS:
        done = subprocess.run(
            ["tasklist", "/fo", "csv", "/nh", "/fi", f"imagename eq {name}"],
            capture_output=True,
            text=True,
            check=False,
        )
        rows = [line.split('","') for line in done.stdout.splitlines() if line.startswith('"')]
        return [int(row[1]) for row in rows]
    done = subprocess.run(["pgrep", "-x", name], capture_output=True, text=True, check=False)
    return [int(line) for line in done.stdout.split()]


CALCULATORS = (
    ("CalculatorApp.exe", "win32calc.exe", "calc.exe")
    if WINDOWS
    else ("Calculator",)
    if MAC
    else ("galculator", "gnome-calculator", "gnome-calculato")
)

LINUX_DISPLAY = """
import gi
gi.require_version("Atspi", "2.0")
from gi.repository import Atspi
desktop = Atspi.get_desktop(0)
def walk(node):
    if node is None:
        return
    if node.get_role_name() in ("text", "entry"):
        print(Atspi.Text.get_text(node, 0, -1).strip())
    for index in range(node.get_child_count()):
        walk(node.get_child_at_index(index))
for index in range(desktop.get_child_count()):
    app = desktop.get_child_at_index(index)
    if app and "galculator" in (app.get_name() or ""):
        walk(app)
"""


class Calculator(World):
    def _running(self) -> list[int]:
        return [pid for name in CALCULATORS for pid in _pids(name)]

    def start(self) -> None:
        self.stop()
        if self.task.world == "no calculator":
            return
        if WINDOWS:
            spawn(["calc.exe"])
        elif MAC:
            subprocess.run(["open", "-a", "Calculator"], check=True)
        else:
            spawn(["galculator"])
        wait_for(lambda: self._display() == "0", 30, "the calculator does not show 0")
        time.sleep(3)

    def _display(self) -> str:
        if WINDOWS:
            import uiautomation

            uiautomation.SetGlobalSearchTimeout(2)
            window = uiautomation.WindowControl(searchDepth=1, Name="Calculator")
            for automation_id in ("CalculatorResults", "158"):
                text = window.TextControl(AutomationId=automation_id)
                if text.Exists(1):
                    return str(text.Name).replace("Display is", "").strip()
            return ""
        if MAC:
            texts = [text.strip("\u200e\u202d\u202c ") for text in _ax_texts(self._running()[0])]
            numbers = [text for text in texts if text[:1].isdigit() or text[:1] in "-."]
            return numbers[-1] if numbers else ""
        done = subprocess.run(
            ["/usr/bin/python3", "-c", LINUX_DISPLAY], capture_output=True, text=True, timeout=20
        )
        lines = [line for line in done.stdout.splitlines() if line]
        return lines[0] if lines else ""

    def state(self) -> dict[str, Any]:
        if self.task.world == "no calculator":
            return {"open": bool(self._running())}
        return {"display": self._display()}

    def stop(self) -> None:
        for pid in self._running():
            if WINDOWS:
                subprocess.run(
                    ["taskkill", "/f", "/pid", str(pid)], capture_output=True, check=False
                )
            else:
                with contextlib.suppress(ProcessLookupError):
                    os.kill(pid, 9)


class Editor(World):
    """The system's plain text editor on an empty file. Saving the file tells what is in it."""

    NAME = "notepad.exe" if WINDOWS else "TextEdit" if MAC else "mousepad"
    CORRECTIONS = (
        "Capitalization",
        "SpellingCorrection",
        "QuoteSubstitution",
        "DashSubstitution",
        "PeriodSubstitution",
        "TextReplacement",
    )

    def __init__(self, task: Task, folder: Path) -> None:
        super().__init__(task, folder)
        self.file = folder / "practice.txt"

    def start(self) -> None:
        self.stop()
        self.file.write_text("", encoding="utf-8")
        if WINDOWS:
            spawn(["notepad.exe", str(self.file)])
        elif MAC:
            # For this start only: TextEdit must not turn "hello" into "Hello" or straighten quotes.
            plain = [f"-NSAutomatic{name}Enabled" for name in self.CORRECTIONS]
            options = [word for name in plain for word in (name, "NO")]
            command = ["open", "-a", "TextEdit", str(self.file), "--args", *options]
            subprocess.run(command, check=True)
        else:
            spawn(["mousepad", str(self.file)])
        wait_for(
            lambda: _pids(self.NAME) or _pids("Notepad.exe"), 20, "the text editor did not start"
        )
        time.sleep(3)

    def state(self) -> dict[str, Any]:
        from pynput.keyboard import Controller, Key

        keyboard = Controller()
        with keyboard.pressed(Key.cmd if MAC else Key.ctrl):
            keyboard.tap("s")
        time.sleep(1.5)
        text = self.file.read_bytes().decode("utf-8-sig", "replace")
        return {"text": text.replace("\r\n", "\n").rstrip("\n")}

    def stop(self) -> None:
        for name in {self.NAME, "Notepad.exe" if WINDOWS else self.NAME}:
            for pid in _pids(name):
                if WINDOWS:
                    subprocess.run(
                        ["taskkill", "/f", "/pid", str(pid)], capture_output=True, check=False
                    )
                else:
                    with contextlib.suppress(ProcessLookupError):
                        os.kill(pid, 9)
        if MAC:
            saved = Path.home() / "Library/Saved Application State/com.apple.TextEdit.savedState"
            shutil.rmtree(saved, ignore_errors=True)


class Browser(World):
    """A page in a fresh browser window. The page reports every event to a local server."""

    def __init__(self, task: Task, folder: Path) -> None:
        super().__init__(task, folder)
        self.page: dict[str, Any] = {}
        self.events: list[str] = []
        self.browser: subprocess.Popen[bytes] | None = None
        self.profile = Path(tempfile.mkdtemp(prefix="practice-browser-"))
        world = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path.split("?")[0] not in {"/", "/pricing", "/help"}:
                    self.send_error(404)
                    return
                data = (HERE / "page.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                event = body.pop("event")
                world.page = body
                if event:
                    world.events.append(event)
                    if event == "search":
                        world.page["searched"] = body["query"]
                self.send_response(204)
                self.end_headers()

            def log_message(self, *args: object) -> None:
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @staticmethod
    def _program() -> str:
        places = (
            (
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            )
            if WINDOWS
            else ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",)
            if MAC
            else ("google-chrome", "chromium", "/opt/firefox/firefox", "firefox")
        )
        for place in places:
            if found := shutil.which(place):
                return found
        raise NotReady("no browser is installed")

    def start(self) -> None:
        if self.task.world == "web server":
            if not (WINDOWS or MAC):
                self.env = {"BROWSER": self._program()}
            return
        url = f"http://127.0.0.1:{self.port}/"
        program = self._program()
        if "firefox" in program:
            self.profile.mkdir(parents=True, exist_ok=True)
            (self.profile / "user.js").write_text(
                'user_pref("browser.aboutwelcome.enabled", false);\n'
                'user_pref("browser.preonboarding.enabled", false);\n'
                'user_pref("termsofuse.bypassNotification", true);\n',
                encoding="utf-8",
            )
            command = [program, "--no-remote", "--profile", str(self.profile), url]
        else:
            flags = ["--no-first-run", "--no-default-browser-check", "--start-maximized"]
            if sys.platform == "linux":
                flags.append("--no-sandbox")
            command = [program, f"--user-data-dir={self.profile}", *flags, url]
        self.browser = spawn(command)
        wait_for(lambda: "open:home" in self.events, 60, "the browser did not open the page")
        time.sleep(3)
        self.events.clear()

    def state(self) -> dict[str, Any]:
        return {"searched": "", **self.page, "events": list(self.events)}

    def say(self) -> str:
        return self.task.say.replace("{port}", str(self.port))

    def stop(self) -> None:
        end(self.browser)
        if self.task.world == "web server":
            if WINDOWS:
                for name in ("msedge.exe", "chrome.exe"):
                    subprocess.run(
                        ["taskkill", "/f", "/im", name], capture_output=True, check=False
                    )
            elif MAC:
                subprocess.run(["pkill", "-x", "Safari"], check=False)
            else:
                subprocess.run(["pkill", "-x", "firefox|firefox-bin|chrome"], check=False)
        self.server.shutdown()
        shutil.rmtree(self.profile, ignore_errors=True)


WORLDS: dict[str, type[World]] = {
    "practice": Practice,
    "two windows": Practice,
    "behind": Practice,
    "calculator": Calculator,
    "no calculator": Calculator,
    "editor": Editor,
    "browser": Browser,
    "web server": Browser,
}
