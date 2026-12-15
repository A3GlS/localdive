import importlib.util
import os
import platform
import shlex
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import Any

import typer

from localdive import __version__, api
from localdive.config import (
    available_profiles,
    config_path,
    load_config,
    profile_config,
    save_config,
)
from localdive.providers.detect import detect_runtimes

app = typer.Typer(help="The open source alternative to OpenAI Skydive.", no_args_is_help=False)
models_app = typer.Typer(help="List and install local models.")
config_app = typer.Typer(help="Inspect and edit the configuration.")
app.add_typer(models_app, name="models")
app.add_typer(config_app, name="config")


def up() -> None:
    if importlib.util.find_spec("PySide6") is None:
        typer.echo('PySide6 is missing. Install it with: uv tool install "localdive[ui]"')
        raise typer.Exit(1)
    from localdive.overlay.app import run_up

    config = load_config()
    api.configure(config)
    run_up(config)


@app.callback(invoke_without_command=True)
def root(ctx: typer.Context) -> None:
    if ctx.invoked_subcommand is None:
        up()


@app.command("up")
def up_command() -> None:
    """Start the overlay, voice input, and hotkeys."""
    up()


def _exit_with_error(result: dict[str, Any]) -> None:
    if result.get("ok"):
        return
    typer.echo(str(result.get("error", "The command failed")))
    raise typer.Exit(1)


def _attach_live_log(runtime: api.Runtime) -> None:
    def step(**data: Any) -> None:
        typer.echo(f"Step {data['step']}/{data['max_steps']}")

    def action(**data: Any) -> None:
        if data["status"] in {"planned", "done", "denied", "error", "failed"}:
            typer.echo(f"{data['action']}: {data['status']}")

    def point(**data: Any) -> None:
        located = data["point"]
        if located.found:
            typer.echo(f"Grounded {data['target']} at {located.x},{located.y}")

    runtime.bus.on("step", step)
    runtime.bus.on("action", action)
    runtime.bus.on("point", point)


def _terminal_confirm(prompt: str) -> bool:
    runtime = api._get_runtime()
    if runtime.overlay is not None:
        return runtime.overlay.ask_confirm(prompt)
    return typer.confirm(prompt, default=False)


@app.command()
def do(
    task: str,
    show: bool = typer.Option(False, "--show"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    yolo: bool = typer.Option(False, "--yolo"),
    profile: str | None = typer.Option(None, "--profile"),
) -> None:
    """Carry out a task or guide you with live step logs."""
    config = profile_config(profile) if profile else load_config()
    config["dry_run"] = dry_run
    config["yolo"] = yolo
    api.configure(config)
    _attach_live_log(api._get_runtime())
    with api._with_task_confirmer(_terminal_confirm):
        result = api.run_task(
            task,
            mode="show" if show else "do",
            max_steps=int(config.get("max_steps", 25)),
        )
    _exit_with_error(result)
    typer.echo(str(result.get("summary", "Done")))


@app.command()
def point(
    what: str,
    dry_run: bool = typer.Option(False, "--dry-run"),
    yolo: bool = typer.Option(False, "--yolo"),
    profile: str | None = typer.Option(None, "--profile"),
) -> None:
    """Point at a screen element without clicking it."""
    config = profile_config(profile) if profile else load_config()
    config["dry_run"] = dry_run
    config["yolo"] = yolo
    api.configure(config)
    _attach_live_log(api._get_runtime())
    typer.echo(f"Locating {what}")
    result = api.point(what)
    _exit_with_error(result)
    typer.echo(f"Pointed at {result['x']},{result['y']}")


@app.command()
def mcp(
    http: str | None = typer.Option(None, "--http"),
    allow_risky: bool = typer.Option(False, "--allow-risky"),
) -> None:
    """Run the MCP server on stdio or loopback HTTP."""
    from localdive.mcp_server import main

    main(http, allow_risky)


def system_ram_gb() -> float:
    if sys.platform == "win32":
        import ctypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [
                ("length", ctypes.c_ulong),
                ("memory_load", ctypes.c_ulong),
                ("total_physical", ctypes.c_ulonglong),
                ("available_physical", ctypes.c_ulonglong),
                ("total_page_file", ctypes.c_ulonglong),
                ("available_page_file", ctypes.c_ulonglong),
                ("total_virtual", ctypes.c_ulonglong),
                ("available_virtual", ctypes.c_ulonglong),
                ("available_extended_virtual", ctypes.c_ulonglong),
            ]

        status = MemoryStatus()
        status.length = ctypes.sizeof(MemoryStatus)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return status.total_physical / 1024**3
        return 0.0
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024**3
    except (AttributeError, OSError, ValueError):
        return 0.0


def gpu_memory_gb() -> float:
    executable = shutil.which("nvidia-smi")
    if executable is None:
        return 0.0
    try:
        result = subprocess.run(
            [executable, "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        values = [float(line.strip()) for line in result.stdout.splitlines() if line.strip()]
        return max(values, default=0.0) / 1024
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return 0.0


def recommend_profile(ram_gb: float, gpu_gb: float = 0.0, apple_silicon: bool = False) -> str:
    if gpu_gb >= 24 or (apple_silicon and ram_gb >= 32):
        return "max"
    if ram_gb < 16:
        return "tiny"
    return "balanced"


def _profile_models(profile: str) -> list[str]:
    config = profile_config(profile)
    return list(dict.fromkeys([config["brain"]["model"], config["eyes"]["model"]]))


def _pull_models(profile: str) -> None:
    executable = shutil.which("ollama")
    if executable is None:
        typer.echo("Ollama is missing. Install it, then run this command again.")
        raise typer.Exit(1)
    for model in _profile_models(profile):
        typer.echo(f"Running ollama pull {model}")
        result = subprocess.run([executable, "pull", model], check=False)
        if result.returncode:
            raise typer.Exit(result.returncode)


@app.command()
def setup(yes: bool = typer.Option(False, "--yes")) -> None:
    """Recommend a profile and install its models with --yes."""
    runtimes = detect_runtimes()
    if runtimes:
        for runtime in runtimes:
            count = len(runtime.models)
            typer.echo(f"Runtime {runtime.runtime}: {count} models at {runtime.base_url}")
    else:
        typer.echo("No local runtime detected. Start Ollama or another compatible server.")
    ram = system_ram_gb()
    gpu = gpu_memory_gb()
    apple = sys.platform == "darwin" and platform.machine() == "arm64"
    profile = recommend_profile(ram, gpu, apple)
    commands = [f"ollama pull {model}" for model in _profile_models(profile)]
    typer.echo(f"Recommended profile: {profile} ({ram:.1f} GB RAM, {gpu:.1f} GB GPU)")
    for command in commands:
        typer.echo(f"Command: {command}")
    if not yes:
        typer.echo("Review the commands, then run 'localdive setup --yes' to run them.")
        return
    _pull_models(profile)
    path = save_config(profile_config(profile))
    typer.echo(f"Saved {path}")


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str
    fix: str = ""


def _permission_checks() -> list[Check]:
    if sys.platform == "win32":
        import ctypes

        elevated = bool(ctypes.windll.shell32.IsUserAnAdmin())
        return [
            Check(
                "Windows input",
                True,
                "Running elevated" if elevated else "Standard process permissions",
                "" if elevated else "Run localdive elevated only when the target app is elevated.",
            )
        ]
    if sys.platform == "darwin":
        try:
            from ApplicationServices import AXIsProcessTrusted
            from Quartz import CGPreflightScreenCaptureAccess

            screen = bool(CGPreflightScreenCaptureAccess())
            accessibility = bool(AXIsProcessTrusted())
            return [
                Check(
                    "Screen Recording",
                    screen,
                    "Granted" if screen else "Missing",
                    "Enable Screen Recording for the host app in System Settings > "
                    "Privacy & Security.",
                ),
                Check(
                    "Accessibility",
                    accessibility,
                    "Granted" if accessibility else "Missing",
                    "Enable Accessibility for the host app in System Settings > "
                    "Privacy & Security.",
                ),
            ]
        except ImportError:
            return [
                Check(
                    "macOS permissions",
                    False,
                    "pyobjc is missing",
                    'Install "localdive[macos]".',
                )
            ]
    return []


def _voice_checks() -> list[Check]:
    if importlib.util.find_spec("sounddevice") is None or importlib.util.find_spec(
        "sherpa_onnx"
    ) is None:
        return [Check("Voice", False, "Voice extras are missing", 'Install "localdive[voice]".')]
    import sounddevice as sd

    checks: list[Check] = []
    try:
        devices = list(sd.query_devices())
        inputs = [device for device in devices if device.get("max_input_channels", 0) > 0]
        checks.append(
            Check(
                "Microphone",
                bool(inputs),
                f"{len(inputs)} input devices: {', '.join(device['name'] for device in inputs)}",
                "Connect a microphone and grant microphone permission to the host app.",
            )
        )
        if inputs:
            started = time.monotonic()
            sd.rec(800, samplerate=16000, channels=1, dtype="float32")
            sd.wait()
            latency = (time.monotonic() - started) * 1000
            checks.append(Check("Audio latency", True, f"{latency:.1f} ms round trip"))
    except Exception as exc:
        checks.append(
            Check(
                "Audio devices",
                False,
                str(exc),
                "Check microphone permissions and drivers.",
            )
        )
    return checks


def doctor_checks(voice: bool = False) -> list[Check]:
    checks = [
        Check(
            "Python",
            sys.version_info >= (3, 10),
            platform.python_version(),
            "Install Python 3.10 or newer.",
        ),
        Check("Operating system", sys.platform in {"win32", "darwin", "linux"}, sys.platform),
    ]
    if sys.platform == "linux":
        wayland = bool(os.environ.get("WAYLAND_DISPLAY"))
        x11 = bool(os.environ.get("DISPLAY"))
        if wayland:
            display = "Wayland with X11 input limits"
        else:
            display = "X11" if x11 else "No display detected"
        checks.append(
            Check(
                "Display",
                x11 or wayland,
                display,
                "Use an X11 session or XWayland, and set DISPLAY.",
            )
        )
    checks.extend(_permission_checks())
    runtimes = detect_runtimes()
    if runtimes:
        for runtime in runtimes:
            models = ", ".join(runtime.models) or "No models"
            checks.append(Check(f"Runtime {runtime.runtime}", True, models))
    else:
        checks.append(
            Check(
                "Local runtime",
                False,
                "No server detected",
                "Start Ollama or an OpenAI-compatible local server.",
            )
        )

    try:
        config = load_config()
        ollama = next((item for item in runtimes if item.runtime == "ollama"), None)
        for role in ("brain", "eyes"):
            model = config[role]["model"]
            present = ollama is not None and model in ollama.models
            checks.append(
                Check(
                    f"Model {role}",
                    present,
                    model if present else f"{model} is not installed",
                    f"Run 'localdive models pull {config['profile']}'.",
                )
            )
    except (OSError, ValueError, KeyError) as exc:
        checks.append(Check("Configuration", False, str(exc), "Run 'localdive setup'."))

    for name, module, extra in (
        ("MCP", "mcp", ""),
        ("Overlay", "PySide6", "ui"),
        ("Voice runtime", "sherpa_onnx", "voice"),
    ):
        installed = importlib.util.find_spec(module) is not None
        optional = bool(extra)
        checks.append(
            Check(
                name,
                installed or optional,
                "Installed" if installed else f"Optional extra {extra} is not installed",
                f'Install "localdive[{extra}]".' if extra else "Reinstall localdive.",
            )
        )
    if voice:
        checks.extend(_voice_checks())
    return checks


@app.command()
def doctor(voice: bool = typer.Option(False, "--voice")) -> None:
    """Check local runtimes, models, permissions, and optional voice devices."""
    for check in doctor_checks(voice):
        line = f"{'OK' if check.ok else 'FIX'} {check.name}: {check.detail}"
        show_fix = (
            not check.ok or check.detail.startswith("Optional") or check.name == "Windows input"
        )
        if check.fix and show_fix:
            line += f" Fix: {check.fix}"
        typer.echo(line)


@models_app.command("list")
def models_list() -> None:
    """List available profiles and models installed in local runtimes."""
    for name, profile in available_profiles().items():
        verified = all(
            profile[section].get("verified", False) for section in ("brain", "eyes", "stt", "tts")
        )
        typer.echo(
            f"{name}: brain={profile['brain']['model']} eyes={profile['eyes']['model']} "
            f"verified={str(verified).lower()}"
        )
    for runtime in detect_runtimes():
        typer.echo(f"Installed at {runtime.runtime}: {', '.join(runtime.models) or 'no models'}")


@models_app.command("pull")
def models_pull(profile: str) -> None:
    """Install and select every model in a profile."""
    _pull_models(profile)
    save_config(profile_config(profile))
    typer.echo(f"Installed and selected {profile}")


@config_app.command("path")
def config_path_command() -> None:
    """Print the configuration file path."""
    typer.echo(str(config_path()))


@config_app.command("show")
def config_show() -> None:
    """Print the effective configuration."""
    import tomli_w

    typer.echo(tomli_w.dumps(load_config()), nl=False)


@config_app.command("edit")
def config_edit() -> None:
    """Open the configuration file in your editor."""
    path = config_path()
    if not path.exists():
        save_config(load_config(), path)
    editor = shlex.split(os.environ.get("EDITOR", "vi"))
    result = subprocess.run([*editor, str(path)], check=False)
    if result.returncode:
        raise typer.Exit(result.returncode)


@app.command()
def version() -> None:
    """Print the localdive version."""
    typer.echo(__version__)


def main() -> None:
    app(prog_name="localdive")
