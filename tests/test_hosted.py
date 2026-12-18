from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
import tomllib
from typer.testing import CliRunner

from localdive import cli, report
from localdive import config as config_module
from localdive.config import hosted_config, redact_secrets, require_hosted_consent
from localdive.providers import OpenAICompatBrain, ProviderError, make_brain


def test_hosted_setup_writes_variable_name_without_key(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = tmp_path / "config.toml"
    secret = "hf-test-secret-value"
    monkeypatch.setattr(config_module, "config_path", lambda: path)
    monkeypatch.setenv("HF_TOKEN", secret)

    result = CliRunner().invoke(cli.app, ["setup", "--hosted", "hf", "--yes"])

    assert result.exit_code == 0, result.output
    stored = tomllib.loads(path.read_text(encoding="utf-8"))
    assert stored["hosted"] == "hf"
    assert stored["hosted_consent"] is True
    assert stored["brain"]["api_key_env"] == "HF_TOKEN"
    assert stored["eyes"]["api_key_env"] == "HF_TOKEN"
    assert stored["decider"]["api_key_env"] == "HF_TOKEN"
    assert secret not in path.read_text(encoding="utf-8")
    assert secret not in result.output


def test_hosted_setup_requires_yes_or_interactive_consent(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = tmp_path / "config.toml"
    monkeypatch.setattr(config_module, "config_path", lambda: path)

    refused = CliRunner().invoke(cli.app, ["setup", "--hosted", "ollama"], input="n\n")
    assert refused.exit_code == 1
    assert not path.exists()

    accepted = CliRunner().invoke(cli.app, ["setup", "--hosted", "ollama"], input="y\n")
    assert accepted.exit_code == 0, accepted.output
    assert tomllib.loads(path.read_text(encoding="utf-8"))["hosted"] == "ollama"


def test_hosted_presets_cover_all_model_roles() -> None:
    hf = hosted_config("hf")
    ollama = hosted_config("ollama")

    for role in ("brain", "eyes", "decider"):
        assert hf[role]["base_url"] == "https://router.huggingface.co/v1"
        assert hf[role]["api_key_env"] == "HF_TOKEN"
        assert ollama[role]["base_url"] == "https://ollama.com/v1"
        assert ollama[role]["api_key_env"] == "OLLAMA_API_KEY"
    assert hf["eyes"]["adapter"] == "generic-json"
    assert ollama["eyes"]["adapter"] == "generic-json"


def test_make_brain_resolves_env_key_without_exposing_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    secret = "hosted-test-key-123"
    monkeypatch.setenv("TEST_HOSTED_KEY", secret)
    seen: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get("authorization"))
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    brain = make_brain(
        {
            "runtime": "openai",
            "base_url": "https://api.example.test/v1",
            "api_key_env": "TEST_HOSTED_KEY",
            "model": "test-model",
        },
        transport=httpx.MockTransport(handler),
    )
    assert isinstance(brain, OpenAICompatBrain)
    assert brain.step([{"role": "user", "content": "Hi"}], []).content == "ok"
    assert seen == [f"Bearer {secret}", f"Bearer {secret}"]


def test_missing_env_names_variable_in_one_line(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MISSING_HOSTED_KEY", raising=False)

    with pytest.raises(ProviderError) as error:
        make_brain(
            {
                "runtime": "openai",
                "base_url": "https://api.example.test/v1",
                "api_key_env": "MISSING_HOSTED_KEY",
                "model": "test-model",
            }
        )

    assert "MISSING_HOSTED_KEY" in str(error.value)
    assert "\n" not in str(error.value)


def test_config_provider_errors_and_logs_redact_keys(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    secret = "hosted-secret-that-must-disappear"
    monkeypatch.setenv("TEST_REDACT_KEY", secret)
    raw = {
        "brain": {
            "runtime": "openai",
            "base_url": "https://api.example.test/v1",
            "api_key": secret,
            "api_key_env": "TEST_REDACT_KEY",
            "model": "test-model",
        }
    }
    assert redact_secrets(raw)["brain"]["api_key"] == "***"

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": {"message": f"upstream echoed {secret}"}})

    brain = make_brain(raw["brain"], transport=httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as error:
        brain.step([{"role": "user", "content": "Hi"}], [])
    assert secret not in str(error.value)

    path = tmp_path / "last-run.log"
    log = report.RunLog(path, "test", raw)
    log.write(f"provider echoed {secret}")
    assert secret not in path.read_text(encoding="utf-8")


def test_config_show_and_do_banner_do_not_print_key(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "hosted-output-secret"
    config = hosted_config("hf")
    config["brain"]["api_key"] = secret
    monkeypatch.setattr(cli, "load_config", lambda: config)
    monkeypatch.setattr(cli, "_run_task", lambda *args, **kwargs: False)

    shown = CliRunner().invoke(cli.app, ["config", "show"])
    run = CliRunner().invoke(cli.app, ["do", "Click Save"])

    assert shown.exit_code == 0, shown.output
    assert secret not in shown.output
    assert 'api_key = "***"' in shown.output
    assert run.exit_code == 0, run.output
    assert run.output.splitlines()[0] == (
        "hosted test mode: screen captures go to router.huggingface.co; "
        "the aim of localdive is fully local"
    )
    assert secret not in run.output


def test_consent_gate_accepts_saved_or_environment_consent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = hosted_config("hf")
    config.pop("hosted_consent")
    monkeypatch.delenv("LOCALDIVE_HOSTED_CONSENT", raising=False)

    with pytest.raises(ValueError, match="LOCALDIVE_HOSTED_CONSENT=1") as error:
        require_hosted_consent(config)
    assert "\n" not in str(error.value)

    monkeypatch.setenv("LOCALDIVE_HOSTED_CONSENT", "1")
    require_hosted_consent(config)
    require_hosted_consent({**config, "hosted_consent": True})


def test_doctor_reports_hosted_mode_and_host(monkeypatch: pytest.MonkeyPatch) -> None:
    config = hosted_config("ollama")
    monkeypatch.setattr(cli, "load_config", lambda: config)
    monkeypatch.setattr(cli, "_system_checks", lambda: iter(()))
    monkeypatch.setattr(cli, "_overlay_check", lambda: cli.Check("Overlay", "ok", "fake"))
    monkeypatch.setattr(cli, "_runtime_checks", lambda config, quick: iter(()))
    monkeypatch.setattr(cli, "prove", lambda runtime, models: iter(()))
    monkeypatch.setattr(cli.api, "Runtime", lambda config: SimpleNamespace(bus=SimpleNamespace()))
    monkeypatch.setattr(cli, "print_events", lambda *args, **kwargs: None)

    checks = list(cli.doctor_checks(quick=True))

    hosted = next(check for check in checks if check.name == "Hosted test mode")
    assert hosted.status == "note"
    assert hosted.detail == "ollama at ollama.com"
