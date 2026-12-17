"""setup and models pull: the right profile, only what is missing, and proof at the end."""

from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from localdive import cli, config, install
from localdive.config import load_config, profile_config, save_config
from localdive.doctor import Check
from localdive.providers import OllamaClient, RuntimeInfo, detect

BALANCED = ["qwen3.5:4b", "mertkayacs/deixis-4b:q4_k_m"]
runner = CliRunner()


def ollama(*models: str) -> RuntimeInfo:
    return RuntimeInfo("ollama", "http://127.0.0.1:11434/v1", list(models))


@pytest.fixture
def pulled(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> list[str]:
    """A computer with 16 GB, an Ollama without models, and an empty configuration folder."""
    asked: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "http://127.0.0.1:11434/api/pull"
        asked.append(json.loads(request.content)["model"])
        layer = {"status": "pulling 1", "digest": "sha256:1", "total": 2_000_000_000}
        lines = [
            {"status": "pulling manifest"},
            layer,
            {**layer, "completed": 1_000_000_000},
            {**layer, "completed": 2_000_000_000},
            {"status": "pulling 2", "digest": "sha256:2", "total": 400, "completed": 400},
            {"status": "success"},
        ]
        return httpx.Response(200, text="\n".join(json.dumps(line) for line in lines))

    monkeypatch.setattr(
        cli, "OllamaClient", lambda url: OllamaClient(url, transport=httpx.MockTransport(answer))
    )
    monkeypatch.setattr(config, "config_path", lambda: tmp_path / "config.toml")
    monkeypatch.setattr(install, "config_path", lambda: tmp_path / "config.toml")
    monkeypatch.setattr(cli, "_computer", lambda: (15.6, 0.0, False))
    monkeypatch.setattr(cli, "detect_runtimes", lambda: [ollama()])
    monkeypatch.setattr(cli, "doctor_checks", lambda: iter([Check("Everything", "ok", "Fine")]))
    monkeypatch.setattr(
        cli, "prove_models", lambda runtime: iter([Check("Language model", "ok", "Fine")])
    )
    return asked


@pytest.mark.parametrize(
    ("ram", "gpu", "apple", "profile"),
    [
        (8, 0, False, "tiny"),
        (15.6, 0, False, "balanced"),
        (16, 0, True, "balanced"),
        (31.2, 0, False, "balanced"),
        (32, 0, True, "max"),
        (15.6, 23.99, False, "max"),
        (64, 16, False, "balanced"),
    ],
)
def test_the_profile_fits_what_the_system_reports(
    ram: float, gpu: float, apple: bool, profile: str
) -> None:
    assert install.recommend_profile(ram, gpu, apple) == profile


def test_setup_alone_changes_nothing(pulled: list[str]) -> None:
    result = runner.invoke(cli.app, ["setup"])

    assert result.exit_code == 0
    assert "Recommended profile: balanced" in result.stdout
    assert [line for line in result.stdout.splitlines() if line.startswith("Command: ")] == [
        f"Command: ollama pull {model}" for model in BALANCED
    ]
    assert "Nothing was changed" in result.stdout
    assert pulled == []
    assert not config.config_path().exists()


def test_setup_yes_downloads_saves_and_proves(pulled: list[str]) -> None:
    result = runner.invoke(cli.app, ["setup", "--yes"])

    assert result.exit_code == 0, result.output
    assert pulled == BALANCED
    assert result.stdout.count("Downloading qwen3.5:4b (2.0 GB)") == 1
    assert "  50 %" in result.stdout
    assert load_config()["profile"] == "balanced"
    assert result.stdout.index("Saved balanced") < result.stdout.index("OK Everything: Fine")


def test_only_what_is_missing_is_downloaded(
    pulled: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "detect_runtimes", lambda: [ollama("qwen3.5:4b", "other:latest")])

    result = runner.invoke(cli.app, ["models", "pull", "balanced"])

    assert result.exit_code == 0, result.output
    assert pulled == BALANCED[1:]
    assert "OK Language model: Fine" in result.stdout


def test_a_separate_decision_model_is_installed_too(
    pulled: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = profile_config("balanced")
    settings["decider"] = {"runtime": "ollama", "model": "mertkayacs/deem-4b"}
    monkeypatch.setattr(install, "profile_config", lambda name: settings)

    runner.invoke(cli.app, ["models", "pull", "balanced"])

    assert pulled == [*BALANCED, "mertkayacs/deem-4b"]


def test_a_model_that_does_not_work_ends_with_exit_code_1(
    pulled: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    broken = Check("Vision model", "fix", "It saw nothing", "Use another one.")
    monkeypatch.setattr(cli, "prove_models", lambda runtime: iter([broken]))

    result = runner.invoke(cli.app, ["models", "pull", "balanced"])

    assert result.exit_code == 1
    assert "To fix: Vision model" in result.stdout


def test_a_failed_download_saves_nothing(
    pulled: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text='{"error": "no space left on device"}')

    monkeypatch.setattr(
        cli, "OllamaClient", lambda url: OllamaClient(url, transport=httpx.MockTransport(refuse))
    )

    result = runner.invoke(cli.app, ["setup", "--yes"])

    assert result.exit_code == 1
    assert "no space left on device" in result.output
    assert not config.config_path().exists()


def test_other_settings_survive_a_change_of_the_profile(pulled: list[str]) -> None:
    mine = profile_config("tiny")
    mine["hotkeys"]["text_box"] = "ctrl+alt+j"
    mine["tts"] = {"engine": "voxcpm", "model": "mine"}
    save_config(mine)

    runner.invoke(cli.app, ["models", "pull", "balanced"])

    now = load_config()
    assert now["hotkeys"]["text_box"] == "ctrl+alt+j"
    assert now["tts"]["engine"] == "voxcpm"
    assert now["brain"]["model"] == "qwen3.5:4b"
    assert now["stt"] == profile_config("balanced")["stt"]


def test_a_broken_file_is_kept_aside(pulled: list[str]) -> None:
    config.config_path().write_text("profile = ")

    result = runner.invoke(cli.app, ["setup", "--yes"])

    assert result.exit_code == 0, result.output
    assert (config.config_path().parent / "config.toml.broken").read_text() == "profile = "
    assert load_config()["profile"] == "balanced"


@pytest.mark.parametrize(
    ("installed", "platform", "words"),
    [
        (True, "linux", ("installed but not running", "ollama serve")),
        (True, "win32", ("installed but not running", "Open the Ollama app")),
        (False, "linux", ("No model server", "https://ollama.com/install.sh | sh")),
        (False, "darwin", ("No model server", "https://ollama.com/download")),
    ],
)
def test_without_a_server_it_says_how_to_get_one(
    pulled: list[str],
    monkeypatch: pytest.MonkeyPatch,
    installed: bool,
    platform: str,
    words: tuple[str, ...],
) -> None:
    monkeypatch.setattr(cli, "detect_runtimes", list)
    monkeypatch.setattr(install.shutil, "which", lambda name: "/bin/ollama" if installed else None)
    monkeypatch.setattr(install.sys, "platform", platform)

    result = runner.invoke(cli.app, ["setup", "--yes"])

    assert result.exit_code == 1
    assert all(word in result.output for word in words)
    assert "Traceback" not in result.output


def test_a_profile_that_does_not_fit_gets_a_warning(pulled: list[str]) -> None:
    result = runner.invoke(cli.app, ["models", "pull", "max"])

    assert "Warning: max needs more memory than this computer has (16 GB" in result.stdout
    assert "localdive models pull balanced" in result.stdout


def test_an_unknown_profile_names_the_known_ones(pulled: list[str]) -> None:
    result = runner.invoke(cli.app, ["models", "pull", "huge"], terminal_width=200)

    assert result.exit_code == 2
    assert "Unknown profile huge" in result.output
    assert "balanced" in result.output


def test_a_busy_server_is_still_found(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ollama answers late while it checks a download. That must not read as "no server"."""

    class Slow(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            time.sleep(0.6)
            body = b'{"models": [{"name": "qwen3.5:4b"}]}'
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args: object) -> None:
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Slow) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        port = server.server_port
        monkeypatch.setattr(
            detect, "_RUNTIMES", (detect._RuntimeSpec("ollama", port, "/api/tags"),)
        )
        found = detect.detect_runtimes()
        server.shutdown()

    assert [runtime.models for runtime in found] == [["qwen3.5:4b"]]


def lmstudio(*models: str) -> RuntimeInfo:
    return RuntimeInfo("lmstudio", "http://127.0.0.1:1234/v1", list(models))


def test_a_server_that_has_the_models_is_used_as_it_is(
    pulled: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """LM Studio has its own names, and it is better than an empty Ollama."""
    names = ["qwen/qwen3.5-4b", "deixis-4b"]
    monkeypatch.setattr(cli, "detect_runtimes", lambda: [ollama(), lmstudio(*names)])

    result = runner.invoke(cli.app, ["setup", "--yes"])

    assert result.exit_code == 0, result.output
    assert pulled == []
    now = load_config()
    assert [now[role]["model"] for role in ("brain", "eyes")] == names
    assert {now[role]["runtime"] for role in ("brain", "eyes")} == {"lmstudio"}


def test_one_vision_model_serves_every_role(
    pulled: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    server = RuntimeInfo("llama.cpp", "http://127.0.0.1:8080/v1", ["Qwen3.5-4B-Q4_K_M.gguf"])
    monkeypatch.setattr(cli, "detect_runtimes", lambda: [server])

    preview = runner.invoke(cli.app, ["setup"])
    result = runner.invoke(cli.app, ["setup", "--yes"])

    assert "It uses Qwen3.5-4B-Q4_K_M.gguf on llama.cpp. Nothing has to be" in preview.stdout
    assert result.exit_code == 0, result.output
    now = load_config()
    assert {now[role]["model"] for role in ("brain", "eyes")} == {"Qwen3.5-4B-Q4_K_M.gguf"}
    assert now["eyes"]["adapter"] == "generic-json"


def test_a_llama_cpp_that_still_loads_its_model_says_so(
    pulled: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """llama.cpp answers with an error and no model until it has loaded one."""
    server = RuntimeInfo("llama.cpp", "http://127.0.0.1:8080/v1", [])
    monkeypatch.setattr(cli, "detect_runtimes", lambda: [server])

    preview = runner.invoke(cli.app, ["setup"])
    result = runner.invoke(cli.app, ["models", "pull", "balanced"])

    assert "llama.cpp is still loading its model. Run this command again in a moment." in (
        preview.stdout
    )
    assert result.exit_code == 1
    assert "llama.cpp is still loading its model" in result.output
    assert "Start llama-server" not in result.output
    assert pulled == []
    assert not config.config_path().exists()


@pytest.mark.parametrize("command", [["setup", "--yes"], ["models", "pull", "balanced"]])
def test_models_that_localdive_cannot_download_are_named(
    pulled: list[str], monkeypatch: pytest.MonkeyPatch, command: list[str]
) -> None:
    monkeypatch.setattr(cli, "detect_runtimes", lambda: [lmstudio("a-model", "another-model")])

    result = runner.invoke(cli.app, command)

    assert result.exit_code == 1
    assert "lmstudio does not have every model of balanced" in result.output
    assert "Download and load them in LM Studio: qwen3.5-4b, deixis-4b" in result.output
    assert pulled == []
    assert not config.config_path().exists()
