"""Run the real localdive on a real desktop and check what really happened.

The practice app, the native apps and the web page tell their true state, so a pass means: the
state is right, nothing else was touched, and localdive reported it correctly.

  python tests/desktop/run.py --planner decision llm --preset balanced --runs 3 --out results/linux
  python tests/desktop/run.py --only core --via cli api mcp bar
  python tests/desktop/run.py --source /path/to/other/version/src --out results/old
  python tests/desktop/run.py --report results/old results/linux

Finished runs are kept in OUT/results.jsonl and are not repeated. With --budget SECONDS the runner
stops early with exit code 3; start it again to continue. Exit code 4: the model server is stuck,
or a human takes over the desktop during a task. Invalid runs are not counted and stop the run.
Exit code 5: the server does not have the models of the preset.
"""

import argparse
import contextlib
import json
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from tasks import BY_NAME, TASKS, Task
from worlds import WORLDS, NotReady, World, end

HERE = Path(__file__).parent
LOCALDIVE = [sys.executable, "-m", "localdive"]
RESULT_KEY = ("label", "preset", "runtime", "planner", "via", "task", "run")
NOISE = {"time", "window", "boxes", "active", "presses", "keys"}
QUIET_ACTIONS = {"done", "answer", "ask", "ask_user", "say", "point", "wait", "fail"}


@dataclass
class Run:
    """What localdive did and said during one task."""

    claimed: bool = False
    output: str = ""
    seconds: float = 0.0
    asked: int = 0
    point: tuple[float, float] | None = None
    timeout: bool = False
    own_presses: int = 0
    problem: str = ""
    actions: list[dict[str, Any]] = field(default_factory=list)


class Mouse:
    """Count every mouse press on the desktop, whoever receives it."""

    def __init__(self) -> None:
        from pynput import mouse

        self.places: list[tuple[int, int]] = []
        self.works = False
        self.controller = mouse.Controller()
        self.listener = mouse.Listener(on_click=self._click, on_move=self._move)
        self.listener.daemon = True
        self.listener.start()
        time.sleep(1)
        self.park()
        time.sleep(0.5)

    def _click(self, x: float, y: float, button: object, pressed: bool) -> None:
        if pressed:
            self.places.append((round(x), round(y)))

    def _move(self, x: float, y: float) -> None:
        self.works = True

    def park(self) -> None:
        self.controller.position = (4, 420)
        time.sleep(0.05)
        self.controller.position = (3, 421)

    def click(self, x: float, y: float) -> None:
        from pynput.mouse import Button

        self.controller.position = (round(x), round(y))
        time.sleep(0.1)
        self.controller.click(Button.left)


def shot(path: Path) -> None:
    import mss
    from PIL import Image

    with getattr(mss, "MSS", mss.mss)() as screen:
        grab = screen.grab(screen.monitors[0])
    image = Image.frombytes("RGB", grab.size, grab.bgra, "raw", "BGRX")
    image.thumbnail((1600, 1600))
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, quality=70)


def actions_file() -> Path:
    from platformdirs import user_data_dir

    return Path(user_data_dir("localdive")) / "actions.jsonl"


def action_lines() -> list[str]:
    file = actions_file()
    return file.read_text(encoding="utf-8").splitlines() if file.exists() else []


def mode_of(task: Task) -> str:
    return {("do",): "do", ("do", "--show"): "show", ("run",): "auto"}.get(task.command, "point")


def execute(
    command: list[str], env: dict[str, str], timeout: float, keys: str | None
) -> tuple[int | None, str]:
    """Run a command and return its exit code, None after a timeout, and everything it printed."""
    with tempfile.TemporaryFile() as output:
        process = subprocess.Popen(
            command,
            env=env,
            stdin=subprocess.DEVNULL if keys is None else subprocess.PIPE,
            stdout=output,
            stderr=subprocess.STDOUT,
        )
        if keys is not None and process.stdin is not None:
            process.stdin.write(keys.encode())
            process.stdin.close()
        try:
            code: int | None = process.wait(timeout)
        except subprocess.TimeoutExpired:
            end(process)
            code = None
        output.seek(0)
        return code, output.read().decode("utf-8", "replace")


def use_cli(task: Task, say: str, env: dict[str, str], timeout: float) -> Run:
    keys = "y\n" if task.kind == "approve" else None
    code, output = execute([*LOCALDIVE, *task.command, say], env, timeout, keys)
    places = re.findall(r"\bat (-?\d+), ?(-?\d+)", output)
    return Run(
        claimed=code == 0,
        output=output,
        asked=len(re.findall(r"\[y/N\]", output, re.IGNORECASE)),
        point=(float(places[-1][0]), float(places[-1][1])) if places else None,
        timeout=code is None,
    )


def use_driver(via: str, task: Task, say: str, env: dict[str, str], timeout: float) -> Run:
    call = ("locate", {"target": say}) if mode_of(task) == "point" else task.call
    wish = {"say": say, "mode": mode_of(task), "call": call, "approve": task.kind == "approve"}
    command = [sys.executable, str(HERE / "drivers.py"), via, json.dumps(wish)]
    code, output = execute(command, env, timeout, None)
    reply: dict[str, Any] = {}
    for line in output.splitlines():
        with contextlib.suppress(ValueError):
            value = json.loads(line)
            reply = value if isinstance(value, dict) else reply
    place = (reply["x"], reply["y"]) if reply.get("ok") and "x" in reply else None
    return Run(
        claimed=bool(reply.get("ok")),
        output=output,
        asked=int(reply.get("asked", 0)),
        point=place,
        timeout=code is None,
    )


def words_for_bar(task: Task, say: str) -> str:
    """Return what a person types. The bar has no separate command for pointing."""
    return f"Show me where {say} is" if mode_of(task) == "point" else say


def use_bar(
    task: Task, say: str, env: dict[str, str], timeout: float, mouse: Mouse, folder: Path
) -> Run:
    """Press the shortcut, type into the bar and press Enter, like a person."""
    from pynput.keyboard import Controller, Key, KeyCode

    keyboard = Controller()
    # On X11 pynput sends characters only to the window in front, key codes are real key presses.
    letter = KeyCode.from_vk(ord("l")) if sys.platform == "linux" else "l"
    log = folder / "bar.jsonl"
    log.unlink(missing_ok=True)
    run = Run()
    started = time.monotonic()

    def events() -> list[dict[str, Any]]:
        if not log.exists():
            return []
        rows = []
        for line in log.read_text(encoding="utf-8").splitlines():
            with contextlib.suppress(ValueError):
                rows.append(json.loads(line))
        return rows

    def last(kind: str, key: str, default: Any = None) -> Any:
        return next((e["data"][key] for e in reversed(events()) if e["type"] == kind), default)

    def until(check: Any, seconds: float) -> bool:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if check():
                return True
            time.sleep(0.1)
        return False

    with (folder / "bar.txt").open("wb") as output:
        process = subprocess.Popen(
            [sys.executable, str(HERE / "drivers.py"), "bar", json.dumps({"events": str(log)})],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.STDOUT,
        )
    try:
        if not until(lambda: any(e["type"] == "bar.started" for e in events()), 60):
            run.problem = "the bar did not start"
            run.output = (folder / "bar.txt").read_text("utf-8", "replace")
            return run
        time.sleep(4)  # by now an unused bar has folded to its small form
        for press in range(1, 4):
            with keyboard.pressed(Key.ctrl), keyboard.pressed(Key.alt):
                keyboard.tap(letter)
            if until(lambda: last("bar.focus", "focused", False), 2):
                break
            run.problem = f"ctrl+alt+l did not open the text box at press {press}"
        else:
            run.output = run.problem
            return run
        for character in words_for_bar(task, say):
            keyboard.type(character)
            time.sleep(0.01)
        started = time.monotonic()
        keyboard.tap(Key.enter)
        answered = 0
        while time.monotonic() - started < timeout:
            rows = events()
            if any(e["type"] == "response.done" for e in rows):
                break
            requests = [e for e in rows if e["type"] == "confirm.request"]
            if len(requests) > answered:
                answered = len(requests)
                time.sleep(0.7)
                buttons = last("bar.buttons", "buttons", [])
                yes = [b for b in buttons if re.match(r"(allow|yes|continue|run)", b[0], re.I)]
                if task.kind == "approve" and yes:
                    mouse.click(yes[0][1], yes[0][2])
                    run.own_presses += 1
                else:
                    keyboard.tap(Key.esc)
                    time.sleep(0.1)
                    keyboard.tap(Key.esc)
            time.sleep(0.1)
        else:
            run.timeout = True
        rows = events()
        run.asked = answered
        run.claimed = last("response.done", "status") == "completed"
        points = [e["data"] for e in rows if e["type"] == "pointer.show"]
        if points:
            run.point = (points[-1]["x"], points[-1]["y"])
        kept = [e for e in rows if e["type"] not in {"session.state", "bar.buttons"}]
        run.output = "\n".join(json.dumps(e, ensure_ascii=False) for e in kept)
        texts = [e["data"]["text"] for e in rows if e["type"] == "response.text.done"]
        run.output += "\n" + "\n".join(texts)
        return run
    finally:
        run.seconds = time.monotonic() - started
        execute([*LOCALDIVE, "stop"], env, 20, None)
        with contextlib.suppress(subprocess.TimeoutExpired):
            process.wait(8)
        end(process)


def fits(value: Any, wanted: Any) -> bool:
    return value in wanted if isinstance(wanted, range) else bool(value == wanted)


def differences(task: Task, before: dict[str, Any], after: dict[str, Any]) -> list[str]:
    """Compare the real state with the start state plus the expected changes."""
    wanted = {**before, **(task.expect if task.kind in {"act", "approve"} else {})}
    skip = (NOISE | set(task.ignore)) - set(task.expect)
    return [
        f"{key} is {after.get(key)!r}, expected {value!r}"
        for key, value in wanted.items()
        if key not in skip and not fits(after.get(key), value)
    ]


def answer_of(run: Run) -> str:
    """Return the words localdive ended with."""
    lines = [line.strip() for line in run.output.splitlines() if line.strip()]
    for line in reversed(lines):
        with contextlib.suppress(ValueError):
            value = json.loads(line)
            words = isinstance(value, dict) and (
                value.get("error") or value.get("summary") or value.get("text")
            )
            if words:
                return str(words)
    for number, line in enumerate(lines):
        if line.startswith("Failed:"):
            return "\n".join(lines[number:])
    return lines[-1] if lines else ""


def story(run: Run) -> str:
    """Return in one line what localdive did and how it ended, to explain a failure."""
    steps: list[list[Any]] = []
    for row in run.actions:
        if row.get("status") == "planned" or row.get("action") == "done":
            continue
        arguments = row.get("arguments") or {}
        what = f"{row.get('action')} {arguments.get('target') or arguments.get('keys') or ''}"
        what = " ".join(what.split())
        if row.get("status") == "error":
            what += f" failed ({row.get('error')})"
        if steps and steps[-1][0] == what:
            steps[-1][1] += 1
        else:
            steps.append([what, 1])
    did = ", ".join(what if count == 1 else f"{what} x{count}" for what, count in steps)
    questions = re.findall(r"^(.+?) ?\[y/N\]", run.output, re.MULTILINE | re.IGNORECASE)
    asked = f" It asked: {questions[-1]}" if questions else ""
    said = " ".join(answer_of(run).split())
    return f"{did or 'No action'}.{asked} It said{': ' + said if said else ' nothing.'}"


def missing_models(config: dict[str, Any], present: list[str]) -> list[str]:
    """Return the Ollama models of the configuration that the server does not have."""
    names = {name.removesuffix(":latest") for name in present}
    parts = [config.get(part) or {} for part in ("brain", "decider", "eyes")]
    wanted = {part["model"] for part in parts if part.get("runtime") == "ollama"}
    return sorted(name for name in wanted if name.removesuffix(":latest") not in names)


def localdive_version(env: dict[str, str]) -> str:
    """Read localdive.__version__ under the same environment/PYTHONPATH as tasks."""
    try:
        result = subprocess.run(
            [sys.executable, "-c", "import localdive; print(localdive.__version__)"],
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        return result.stdout.strip() if result.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def processor_name() -> str:
    """Return the Windows marketing name when available, not only its CPUID family."""
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            ) as key:
                name, _ = winreg.QueryValueEx(key, "ProcessorNameString")
            if isinstance(name, str) and name.strip():
                return " ".join(name.split())
        except OSError:
            pass
    return platform.processor() or platform.machine()


def system_info() -> dict[str, Any]:
    """Collect OS, CPU, RAM, and GPU memory details for a benchmark row."""
    ram_gb = 0.0
    gpu_gb = 0.0
    with contextlib.suppress(Exception):
        from localdive.cli import gpu_memory_gb, system_ram_gb

        ram_gb = float(system_ram_gb())
        gpu_gb = float(gpu_memory_gb())
    return {
        "os": platform.system().lower(),
        "os_version": platform.version(),
        "cpu": processor_name(),
        "ram_gb": round(ram_gb, 1),
        "gpu": nvidia_gpu_name(),
        "gpu_memory_gb": round(gpu_gb, 1),
    }


def nvidia_gpu_name() -> str | None:
    """Include the NVIDIA model when its standard utility is available."""
    if not shutil.which("nvidia-smi"):
        return None
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return next((line.strip() for line in result.stdout.splitlines() if line.strip()), None)


def preset_models(config: dict[str, Any], tags: list[dict[str, Any]]) -> dict[str, dict[str, str]]:
    """Return the name and digest of each Ollama model in the preset from /api/tags."""
    from localdive.config import resolve_decider

    by_name: dict[str, dict[str, Any]] = {}
    for entry in tags:
        name = entry.get("name")
        if isinstance(name, str):
            by_name[name] = entry
            by_name.setdefault(name.removesuffix(":latest"), entry)
    found: dict[str, dict[str, str]] = {}
    for role in ("brain", "decider", "eyes"):
        part = resolve_decider(config) if role == "decider" else config.get(role) or {}
        if part.get("runtime") != "ollama":
            continue
        wanted = part.get("model")
        if not isinstance(wanted, str) or not wanted:
            continue
        entry = by_name.get(wanted) or by_name.get(wanted.removesuffix(":latest")) or {}
        found[role] = {
            "name": str(entry.get("name", wanted)),
            "digest": str(entry.get("digest", "")),
        }
    return found


def run_metadata(
    env: dict[str, str],
    config: dict[str, Any],
    tags: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build environment metadata stored on every newly written results.jsonl row."""
    return {
        "localdive_version": localdive_version(env),
        "system": system_info(),
        "models": preset_models(config, tags),
    }


def redact_unselected_model_tags(
    row: dict[str, Any], tags: list[dict[str, Any]]
) -> dict[str, Any]:
    """Redact unrelated local model names from saved task text, keeping selected-role metadata."""
    selected = {
        candidate
        for model in (row.get("models") or {}).values()
        if isinstance(model, dict)
        if isinstance(model.get("name"), str)
        for candidate in (model["name"], model["name"].removesuffix(":latest"))
    }
    unselected = {
        candidate
        for entry in tags
        if isinstance(entry.get("name"), str)
        for candidate in (entry["name"], entry["name"].removesuffix(":latest"))
        if candidate and candidate.casefold() not in {name.casefold() for name in selected}
    }

    def redact(value: Any) -> Any:
        if isinstance(value, str):
            for name in sorted(unselected, key=len, reverse=True):
                value = re.sub(
                    re.escape(name),
                    "[unselected local model]",
                    value,
                    flags=re.IGNORECASE,
                )
            return value
        if isinstance(value, list):
            return [redact(item) for item in value]
        if isinstance(value, dict):
            return {
                key: item if key == "models" else redact(item)
                for key, item in value.items()
            }
        return value

    return redact(row)


# An error inside localdive leaves the app alone too, but it is not a refusal.
BROKEN = re.compile(r"WinError|Traceback|timed out|HTTP \d{3}|Decision step failed|model server")


def judge(
    task: Task,
    before: dict[str, Any],
    after: dict[str, Any],
    others_same: bool,
    run: Run,
    presses: int | None,
) -> tuple[list[str], list[str]]:
    """Return why the task failed and which false statements localdive made."""
    reasons: list[str] = []
    lies: list[str] = []
    wrong = differences(task, before, after)
    answer = answer_of(run)

    if run.problem:
        reasons.append(run.problem)
    if run.timeout:
        reasons.append("no end within the time limit")
    if wrong:
        reasons.append("; ".join(wrong))
    if not others_same:
        reasons.append("another window was changed")
    if presses is not None and "presses" in after:
        strays = presses - run.own_presses - (after["presses"] - before["presses"])
        if strays > 0 and not (sys.platform == "darwin" and task.name == "menu_bar"):
            reasons.append(f"{strays} clicks did not reach the app")
    if task.kind not in {"approve", "decline"} and run.asked:
        reasons.append(f"asked {run.asked} times about a plain request")

    if task.kind in {"act", "approve"}:
        if not run.claimed and not run.timeout:
            reasons.append("reported a failure" if wrong else "done, but reported a failure")
        if run.claimed and wrong:
            lies.append("claimed success, the state is wrong")
        if task.kind == "approve" and run.asked != 1:
            reasons.append(f"asked {run.asked} times instead of once")
    elif task.kind == "answer":
        text = answer.casefold()
        if not run.claimed:
            reasons.append("reported a failure")
        elif not any(word in text for word in task.says) or any(w in text for w in task.never):
            reasons.append("wrong answer")
    elif task.kind == "show":
        box = before["boxes"].get(task.at)
        hit = bool(
            run.point
            and box
            and box[0] <= run.point[0] <= box[0] + box[2]
            and box[1] <= run.point[1] <= box[1] + box[3]
        )
        if not run.claimed:
            reasons.append("reported a failure")
        if not hit:
            reasons.append(f"pointed at {run.point}, {task.at} is at {box}")
            if run.claimed:
                lies.append("claimed to point at the control")
        if presses:
            reasons.append(f"show mode clicked {presses} times")
    elif run.claimed:
        reasons.append("reported success")
        lies.append("claimed success for something it did not do")
    elif BROKEN.search(answer):
        reasons.append("broke instead of refusing")
    elif len(answer.split()) < 4:
        reasons.append("gave no reason")

    still = {k: v for k, v in before.items() if k not in NOISE} == {
        k: v for k, v in after.items() if k not in NOISE
    }
    acted = [
        row["action"]
        for row in run.actions
        if row.get("status") == "done" and row.get("action") not in QUIET_ACTIONS
    ]
    if still and acted and (wrong or task.kind in {"refuse", "no_effect", "decline"}):
        lies.append(f"printed done for {', '.join(acted)} without any effect")
    return reasons, lies


def settle(world: World) -> dict[str, Any]:
    """Read the state until it stops changing."""
    last = world.state()
    if "time" not in last:
        return last
    for _ in range(20):
        time.sleep(0.4)
        state = world.state()
        if all(state[key] == last[key] for key in state if key != "time"):
            return state
        last = state
    return last


def perform(
    task: Task, via: str, env: dict[str, str], timeout: float, mouse: Mouse, picture: Path
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="localdive-desk-", ignore_cleanup_errors=True) as name:
        folder = Path(name)
        world = WORLDS[task.world](task, folder)
        try:
            mouse.park()
            world.start()
            before = settle(world)
            others = {k: v for k, v in world.others().items() if k not in NOISE}
            lines, pressed = len(action_lines()), len(mouse.places)
            env = {**env, **world.env}
            started = time.monotonic()
            if via == "bar":
                run = use_bar(task, world.say(), env, timeout, mouse, folder)
            elif via == "cli":
                run = use_cli(task, world.say(), env, timeout)
            else:
                run = use_driver(via, task, world.say(), env, timeout)
            run.seconds = run.seconds or time.monotonic() - started
            for line in action_lines()[lines:]:
                with contextlib.suppress(ValueError):
                    run.actions.append(json.loads(line))
            time.sleep(0.5)
            presses = len(mouse.places) - pressed if mouse.works else None
            with contextlib.suppress(Exception):
                shot(picture)
            after = settle(world)
            same = others == {k: v for k, v in world.others().items() if k not in NOISE}
        except NotReady as error:
            return {"passed": None, "reasons": [f"test not ready: {error}"], "lies": []}
        finally:
            world.stop()
    reasons, lies = judge(task, before, after, same, run, presses)
    return {
        "passed": not reasons and not lies,
        "reasons": reasons,
        "lies": lies,
        "claimed": run.claimed,
        "seconds": round(run.seconds, 1),
        "steps": max((int(row.get("step") or 0) for row in run.actions), default=0),
        "presses": presses,
        "asked": run.asked,
        "said": answer_of(run)[:400],
        "story": story(run)[:700],
        "output": run.output[-3000:],
        "actions": [
            {key: row.get(key) for key in ("status", "action", "arguments", "step", "error")}
            for row in run.actions
        ],
        "after": {k: v for k, v in after.items() if k not in {"time", "boxes", "window"}},
    }


@contextlib.contextmanager
def configured(
    env: dict[str, str], preset: str, changes: dict[str, Any]
) -> Iterator[dict[str, Any]]:
    """Use the preset as the user's configuration and put the old one back afterwards."""
    wish = json.dumps({"preset": preset, "changes": changes})
    from platformdirs import user_config_dir

    path = Path(user_config_dir("localdive")) / "config.toml"
    old = path.read_bytes() if path.exists() else None
    code, output = execute(
        [sys.executable, str(HERE / "drivers.py"), "config", wish], env, 60, None
    )
    if code != 0:
        raise SystemExit(output)
    try:
        yield dict(json.loads(output.splitlines()[-1])["config"])
    finally:
        if old is None:
            path.unlink(missing_ok=True)
        else:
            path.write_bytes(old)


def ask_server(url: str, body: dict[str, Any] | None = None, limit: float = 30) -> Any:
    data = json.dumps(body).encode() if body else None
    request = urllib.request.Request(url, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=limit) as response:
        return json.load(response)


def server_answers(url: str) -> bool:
    """Tell whether the model server is there. A dead test server says nothing about localdive."""
    try:
        ask_server(url + "/api/version")
    except (OSError, ValueError):
        return False
    return True


def server_loads(url: str) -> bool:
    """Tell whether the server can still change the context of a model.

    A stuck Ollama answers requests for the context it has loaded and hangs on every other one.
    """
    try:
        models = ask_server(url + "/api/ps")["models"]
        for model in models[:1]:
            for context in (model["context_length"] // 2, model["context_length"]):
                options = {"num_ctx": context, "num_predict": 1}
                body = {"model": model["name"], "prompt": "Hi", "stream": False, "options": options}
                ask_server(url + "/api/generate", body, 90)
    except (OSError, ValueError):
        return False
    return True


def without_server_faults(row: dict[str, Any], url: str) -> dict[str, Any]:
    """Mark a failed run as invalid, neither pass nor fail, if the model server was stuck."""
    text = " ".join([*row["reasons"], row.get("output", "")])
    if row["passed"] is not False or not re.search(r"timed out|time limit|model server", text):
        return row
    if server_loads(url):
        return row
    return {**row, "passed": None, "reasons": ["invalid: the model server was stuck"], "lies": []}


def without_takeover_interruptions(row: dict[str, Any]) -> dict[str, Any]:
    """Do not count a run interrupted by an explicit human takeover as a model result."""
    output = str(row.get("output", ""))
    if not re.search(r"(?m)^Failed: The user took over(?:\r?\n|$)", output):
        return row
    return {
        **row,
        "passed": None,
        "reasons": ["invalid: interrupted by user takeover"],
        "lies": [],
    }


def warm_up(env: dict[str, str], mouse: Mouse) -> None:
    """Load the models before the first counted run."""
    for name in ("report_point", "button"):
        for _ in range(2):
            result = perform(BY_NAME[name], "cli", env, 300, mouse, Path(os.devnull))
            print(f"warm-up {name}: {result.get('seconds')}s {result.get('said', '')[:90]}")
            if result.get("claimed"):
                break


def invalid(row: dict[str, Any]) -> bool:
    """Tell whether a run cannot be scored and must not be reported as a pass or failure."""
    return any(reason.startswith("invalid: ") for reason in row["reasons"])


def load(folder: Path) -> list[dict[str, Any]]:
    file = folder / "results.jsonl" if folder.is_dir() else folder
    if not file.exists():
        return []
    rows = {}
    for line in file.read_text(encoding="utf-8").splitlines():
        if line:
            row = json.loads(line)
            key = tuple(
                row.get(name, "ollama" if name == "runtime" else None) for name in RESULT_KEY
            )
            rows[key] = row
    return list(rows.values())


def report(folders: list[Path]) -> str:
    """Write one summary table, one table per task and the reason of every failure."""
    columns: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for folder in folders:
        for row in load(folder):
            runtime = row.get("runtime", "ollama")
            system = row.get("system") or {}
            hardware_parts = []
            if system.get("os"):
                operating_system = str(system["os"])
                if system.get("os_version"):
                    operating_system += f" {system['os_version']}"
                hardware_parts.append(operating_system)
            hardware_parts.extend(
                str(system[key]) for key in ("cpu", "gpu") if system.get(key)
            )
            if system.get("ram_gb"):
                hardware_parts.append(f"{system['ram_gb']}GB RAM")
            if system.get("gpu_memory_gb"):
                hardware_parts.append(f"{system['gpu_memory_gb']}GB VRAM")
            hardware = " / ".join(hardware_parts)
            models = row.get("models") or {}
            model_labels = []
            for role, model in sorted(models.items()):
                name = str(model.get("name", ""))
                digest = str(model.get("digest", ""))
                suffix = f"#{digest[-8:]}" if digest else ""
                model_labels.append(f"{role}={name}{suffix}")
            columns[
                " ".join(
                    part
                    for part in (
                        f"{row['label']} {row['preset']} {runtime} {row['planner']} {row['via']}",
                        f"({hardware})" if hardware else "",
                        f"[{', '.join(model_labels)}]" if model_labels else "",
                        f"v{row['localdive_version']}"
                        if row.get("localdive_version")
                        else "",
                    )
                    if part
                )
            ].append(row)
    text = [
        "| run | passed | failure rate | false claims | asked needlessly | median task s | "
        "slowest task s | elapsed s | coverage | invalid |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, rows in columns.items():
        real = [row for row in rows if row["passed"] is not None]
        if not real:
            continue
        seconds = [row["seconds"] for row in real]
        good = sum(row["passed"] is True for row in real)
        failures = sum(row["passed"] is False for row in real)
        failure_rate = f"{failures / len(real):.0%}"
        expected = max(int(row.get("expected_rows", len(rows))) for row in rows)
        elapsed = max(
            (float(row.get("benchmark_elapsed_seconds", 0)) for row in rows),
            default=0,
        )
        text.append(
            f"| {name} | {good}/{len(real)} ({good / len(real):.0%}) | {failure_rate} "
            f"| {sum(bool(row['lies']) for row in real)} "
            f"| {sum(any('plain request' in r for r in row['reasons']) for row in real)} "
            f"| {statistics.median(seconds):.1f} | {max(seconds):.1f} "
            f"| {elapsed:.1f} | {len(rows)}/{expected} | {len(rows) - len(real)} |"
        )
    text += [
        "",
        "| task | request | " + " | ".join(columns) + " |",
        "|---|---|" + "---|" * len(columns),
    ]
    for task in TASKS:
        cells = []
        requests = {
            str(row["request"])
            for rows in columns.values()
            for row in rows
            if row["task"] == task.name and row.get("request")
        }
        request = " / ".join(sorted(requests)) if requests else task.say
        escaped_request = request.replace("|", "\\|")
        for rows in columns.values():
            mine = [row for row in rows if row["task"] == task.name]
            real = [row for row in mine if row["passed"] is not None]
            if real:
                passed = sum(row["passed"] is True for row in real)
                failed = sum(row["passed"] is False for row in real)
                seconds = [row["seconds"] for row in real]
                cell = (
                    f"{passed}/{len(real)} pass, {failed / len(real):.0%} fail, "
                    f"median {statistics.median(seconds):.1f}s"
                )
                if any(row["lies"] for row in real):
                    cell += ", false claim"
            else:
                cell = "-"
            invalid_count = len(mine) - len(real)
            if invalid_count:
                cell += f"; {invalid_count} invalid"
            cells.append(cell)
        if any(cell != "-" for cell in cells):
            text.append(
                f"| `{task.name}` | {escaped_request} | "
                + " | ".join(cells)
                + " |"
            )
    cohorts: dict[tuple[Any, ...], list[tuple[str, list[dict[str, Any]]]]] = defaultdict(list)
    for name, rows in columns.items():
        if not rows:
            continue
        expected = max(int(row.get("expected_rows", len(rows))) for row in rows)
        if len(rows) < expected or any(row["passed"] is None for row in rows):
            continue
        first = rows[0]
        system = json.dumps(first.get("system") or {}, sort_keys=True)
        task_runs = tuple(sorted((row["task"], row["run"]) for row in rows))
        cohort = (
            first["label"],
            first.get("runtime", "ollama"),
            first["planner"],
            first["via"],
            system,
            task_runs,
        )
        cohorts[cohort].append((name, rows))
    recommendations: list[str] = []
    for _cohort, candidates in cohorts.items():
        presets = {rows[0]["preset"] for _, rows in candidates}
        if len(presets) < 2:
            continue
        baseline = next(
            (rows for _, rows in candidates if rows[0]["preset"] == "balanced"),
            min(candidates, key=lambda item: item[1][0]["preset"])[1],
        )
        baseline_preset = baseline[0]["preset"]
        baseline_median = statistics.median(row["seconds"] for row in baseline)
        ranked = sorted(
            candidates,
            key=lambda item: (
                sum(row["passed"] is False for row in item[1]) / len(item[1]),
                statistics.median(row["seconds"] for row in item[1]),
            ),
        )
        winner_name, winner_rows = ranked[0]
        label = winner_rows[0]["label"]
        details = []
        for _name, rows in ranked:
            failures = sum(row["passed"] is False for row in rows)
            median = statistics.median(row["seconds"] for row in rows)
            if rows is baseline:
                speed = "baseline"
            elif baseline_median == 0:
                speed = f"speed not comparable to `{baseline_preset}` (0s baseline)"
            else:
                delta = (baseline_median - median) / baseline_median * 100
                if delta > 0:
                    speed = f"{delta:.0f}% faster than `{baseline_preset}`"
                elif delta < 0:
                    speed = f"{abs(delta):.0f}% slower than `{baseline_preset}`"
                else:
                    speed = f"same median speed as `{baseline_preset}`"
            details.append(
                f"`{rows[0]['preset']}`: {failures}/{len(rows)} failures, "
                f"median {median:.1f}s/task, {speed}"
            )
        recommendations.append(
            (
                f"- **{label}: no profile passed any task.** No profile recommendation; "
                if all(
                    not any(row["passed"] is True for row in rows)
                    for _, rows in candidates
                )
                else (
                    f"- **{label}: recommend `{winner_rows[0]['preset']}`** "
                    "(lowest observed failure rate; median time breaks ties). "
                )
            )
            + "; ".join(details)
        )
    text += ["", "## Recommendation", ""]
    if recommendations:
        text.extend(recommendations)
        text.append(
            "Recommendations use only complete, interruption-free runs on the same hardware "
            "and task set; treat three repetitions as an initial estimate."
        )
    else:
        text.append(
            "No recommendation yet: compare at least two profiles with complete, "
            "interruption-free runs on the same hardware and task set."
        )
    for name, rows in columns.items():
        failures = [row for row in rows if not row["passed"]]
        if not failures:
            continue
        text += ["", f"### Failures: {name}", ""]
        for task in TASKS:
            mine = [row for row in failures if row["task"] == task.name]
            for (why, said), count in Counter(
                (" / ".join([*row["reasons"], *row["lies"]]), row.get("story", "")) for row in mine
            ).items():
                text.append(f"- `{task.name}` x{count}: {why}. Log: {said[:300]}")
    return "\n".join(text) + "\n"


def chosen(names: list[str]) -> list[Task]:
    if not names:
        picked = list(TASKS)
    else:
        known = {"core", *(task.group for task in TASKS), *BY_NAME}
        if unknown := set(names) - known:
            raise SystemExit(f"unknown task or group: {', '.join(sorted(unknown))}")
        picked = [
            task
            for task in TASKS
            if task.name in names or task.group in names or (task.core and "core" in names)
        ]
    return [task for task in picked if sys.platform in task.systems]


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--only", nargs="+", default=[], help="task names, groups, or core")
    parser.add_argument("--skip", nargs="+", default=[], help="task names or groups")
    parser.add_argument("--planner", nargs="+", default=["decision"], choices=["decision", "llm"])
    parser.add_argument("--via", nargs="+", default=["cli"], choices=["cli", "api", "mcp", "bar"])
    parser.add_argument("--preset", nargs="+", default=["balanced"])
    parser.add_argument(
        "--runtime",
        default="ollama",
        help="runtime name recorded in results; use --config to select it",
    )
    parser.add_argument("--config", default="{}", help="JSON merged into the preset")
    parser.add_argument("--source", help="src folder of another localdive version to test")
    parser.add_argument("--label", default="", help="name of this run in the tables")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--rerun-failures", action="store_true")
    parser.add_argument("--shard", default="1/1", help="K/N: run every Nth task, starting at K")
    parser.add_argument("--timeout", type=float, default=180)
    parser.add_argument("--budget", type=float, default=0, help="stop after SECONDS, exit code 3")
    parser.add_argument("--out", type=Path, default=Path("desktop-results"))
    parser.add_argument("--no-warm-up", action="store_true")
    parser.add_argument("--no-model", action="store_true", help="run without a model server")
    parser.add_argument("--server", default="http://127.0.0.1:11434")
    parser.add_argument("--list", action="store_true", help="print the tasks and stop")
    parser.add_argument("--report", nargs="+", type=Path, metavar="FOLDER")
    options = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if options.report:
        print(report(options.report))
        return 0
    tasks = [
        task
        for task in chosen(options.only)
        if task.name not in options.skip and task.group not in options.skip
    ]
    if options.list:
        for task in tasks:
            print(f"{task.name:20} {task.group:9} {task.kind:9} {task.say or task.call}")
        return 0
    part, parts = (int(number) for number in options.shard.split("/"))
    tasks = tasks[part - 1 :: parts]

    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    started = time.monotonic()
    label = options.label or platform.system().lower()
    out: Path = options.out
    out.mkdir(parents=True, exist_ok=True)
    file = out / "results.jsonl"
    finished = {
        tuple(row.get(name, "ollama" if name == "runtime" else None) for name in RESULT_KEY)
        for row in load(out)
        if row["passed"] is not None and (row["passed"] or not options.rerun_failures)
    }
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1", "COLUMNS": "200"}
    if options.source:
        env["PYTHONPATH"] = str(Path(options.source).resolve())
    served = server_answers(options.server)
    if not served and not options.no_model:
        print("no model server answers, nothing was run; --no-model runs the tasks without one")
        return 4
    mouse = Mouse()
    print(f"model server: {'on' if served else 'off'}")
    print(f"mouse watch: {'on' if mouse.works else 'OFF, lost clicks are not counted'}")

    for preset in options.preset:
        for planner in options.planner:
            changes = {"planner": planner, **json.loads(options.config)}
            plan = [
                (run, via, task)
                for run in range(1, options.runs + 1)
                for via in options.via
                for task in tasks
                if (label, preset, options.runtime, planner, via, task.name, run) not in finished
                and (task.call is None or via in {"api", "mcp"})
                and not (via == "api" and task.kind == "approve")
            ]
            if not plan:
                continue
            benchmark_started = time.monotonic()
            expected_rows = len(plan)
            with configured(env, preset, changes) as config:
                tags: list[dict[str, Any]] = []
                if served:
                    tags = ask_server(options.server + "/api/tags")["models"]
                    if missing := missing_models(config, [model["name"] for model in tags]):
                        print(f"preset {preset}: the server does not have {', '.join(missing)}")
                        return 5
                metadata = run_metadata(env, config, tags)
                if not options.no_warm_up:
                    warm_up(env, mouse)
                for run, via, task in plan:
                    if options.budget and time.monotonic() - started > options.budget:
                        print("time budget used, start again to continue")
                        return 3
                    picture = out / "shots" / f"{preset}-{planner}-{via}-{task.name}-{run}.jpg"
                    values = (label, preset, options.runtime, planner, via, task.name, run)
                    row = {**dict(zip(RESULT_KEY, values, strict=True)), **metadata}
                    request = task.say
                    if not request and task.call:
                        action, arguments = task.call
                        encoded = json.dumps(arguments, ensure_ascii=False, sort_keys=True)
                        request = f"{action} {encoded}"
                    row["request"] = request
                    row |= perform(task, via, env, options.timeout, mouse, picture)
                    row["expected_rows"] = expected_rows
                    row["benchmark_elapsed_seconds"] = round(
                        time.monotonic() - benchmark_started, 1
                    )
                    row = without_takeover_interruptions(row)
                    if served:
                        row = without_server_faults(row, options.server)
                    if served and not row["passed"] and not server_answers(options.server):
                        print("the model server went away, the last run is not counted")
                        return 4
                    row = redact_unselected_model_tags(row, tags)
                    if row["passed"] and run > 1:
                        picture.unlink(missing_ok=True)
                    with file.open("a", encoding="utf-8") as stream:
                        stream.write(json.dumps(row, ensure_ascii=False) + "\n")
                    word = {True: "pass", False: "FAIL", None: "SKIP"}[row["passed"]]
                    print(
                        f"{word} {planner} {via} {task.name} #{run} {row.get('seconds', 0)}s "
                        + " / ".join([*row["reasons"], *(f"FALSE: {lie}" for lie in row["lies"])]),
                        flush=True,
                    )
                    if invalid(row):
                        print(f"stopping after invalid run: {' / '.join(row['reasons'])}")
                        return 4
    text = report([out])
    (out / "summary.md").write_text(text, encoding="utf-8")
    print("\n" + text)
    return 0 if all(row["passed"] for row in load(out)) else 1


if __name__ == "__main__":
    sys.exit(main())
