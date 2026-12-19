"""Tests for api_key_env resolution, secret redaction, and remote OpenAI-compat behavior."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from localdive import cli, report
from localdive.config import redact_secrets, resolve_decider
from localdive.events import EventBus
from localdive.providers import OpenAICompatBrain, ProviderError, make_brain


def test_make_brain_reads_api_key_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TEST_REMOTE_KEY", "secret-token-123")
    seen_headers: list[str | None] = []
    seen_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.append(request.headers.get("authorization"))
        seen_urls.append(str(request.url))
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "ok"}}]},
        )

    brain = make_brain(
        {
            "runtime": "openai",
            "base_url": "https://api.example.test/v1",
            "api_key_env": "TEST_REMOTE_KEY",
            "model": "qwen-test",
        },
        role="brain",
        transport=httpx.MockTransport(handler),
    )
    assert isinstance(brain, OpenAICompatBrain)
    reply = brain.step([{"role": "user", "content": "hi"}], [])
    assert reply.content == "ok"
    assert all(h == "Bearer secret-token-123" for h in seen_headers)
    # Non-loopback endpoints should not receive LM Studio /api/v1/models probes.
    assert not any("/api/v1/models" in url for url in seen_urls)


def test_literal_api_key_wins_over_api_key_env_and_both_are_redacted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TEST_ENV_BACKUP_KEY", "sk-env-backup-secret")
    seen_headers: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.append(request.headers.get("authorization"))
        return httpx.Response(
            500,
            json={
                "error": {
                    "message": (
                        "gateway echoed literal sk-literal-primary-secret "
                        "and env sk-env-backup-secret"
                    )
                }
            },
        )

    brain = make_brain(
        {
            "runtime": "openai",
            "base_url": "https://api.example.test/v1",
            "api_key": "sk-literal-primary-secret",
            "api_key_env": "TEST_ENV_BACKUP_KEY",
            "model": "qwen-test",
        },
        role="brain",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(ProviderError) as exc_info:
        brain.step([{"role": "user", "content": "hi"}], [])
    assert seen_headers == ["Bearer sk-literal-primary-secret"]
    err_text = str(exc_info.value)
    assert "sk-literal-primary-secret" not in err_text
    assert "sk-env-backup-secret" not in err_text
    assert "***" in err_text


def test_env_backed_key_redacted_in_provider_error_log_file_and_logs_cli(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    synthetic_key = "sk-synthetic-env-secret-987654"
    monkeypatch.setenv("TEST_GATEWAY_ENV_KEY", synthetic_key)
    fake_log = tmp_path / "last-run.log"
    monkeypatch.setattr(report, "log_path", lambda: fake_log)
    monkeypatch.setattr(cli, "log_path", lambda: fake_log)

    config = {
        "profile": "balanced",
        "planner": "decision",
        "brain": {
            "runtime": "openai",
            "base_url": "https://api.example.test/v1",
            "api_key_env": "TEST_GATEWAY_ENV_KEY",
            "model": "qwen-test",
        },
    }
    monkeypatch.setattr(cli, "load_config", lambda: config)

    def echo_500(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            500,
            json={"error": {"message": f"upstream rejected Bearer {synthetic_key}"}},
        )

    brain = make_brain(
        config["brain"],
        role="brain",
        transport=httpx.MockTransport(echo_500),
    )
    bus = EventBus()
    with report.logged_run(bus, "Click Submit", config):
        with pytest.raises(ProviderError) as exc_info:
            brain.step([{"role": "user", "content": "hi"}], [])
        err_text = str(exc_info.value)
        assert synthetic_key not in err_text
        assert "***" in err_text
        bus.emit("error", error=err_text)
        # Also verify RunLog itself redacts even if an unredacted error reaches the bus.
        bus.emit("error", error=f"raw gateway failure for {synthetic_key}")

    log_text = fake_log.read_text(encoding="utf-8")
    assert synthetic_key not in log_text
    assert "***" in log_text

    result = CliRunner().invoke(cli.app, ["logs"])
    assert result.exit_code == 0
    assert synthetic_key not in result.stdout
    assert "***" in result.stdout

    # Even if an older log file already contained the secret, `localdive logs` scrubs output.
    fake_log.write_text(f"    0.1  Problem: echoed {synthetic_key}\n", encoding="utf-8")
    scrubbed = CliRunner().invoke(cli.app, ["logs"])
    assert scrubbed.exit_code == 0
    assert synthetic_key not in scrubbed.stdout
    assert "***" in scrubbed.stdout


def test_make_brain_missing_api_key_env_raises_clear_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("MISSING_KEY_VAR", raising=False)
    with pytest.raises(ProviderError) as exc_info:
        make_brain(
            {
                "runtime": "openai",
                "base_url": "https://api.example.test/v1",
                "api_key_env": "MISSING_KEY_VAR",
                "model": "qwen-test",
            },
            role="brain",
        )
    assert exc_info.value.kind == "missing"
    assert "MISSING_KEY_VAR" in str(exc_info.value)
    assert "MISSING_KEY_VAR" in exc_info.value.fix


def test_resolve_decider_and_make_brain_keep_both_api_key_env_and_prefer_ipv4(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LLM_API_KEY", "sk-both-check-secret")
    config = {
        "brain": {
            "runtime": "openai",
            "base_url": "https://api.example.test/v1",
            "api_key_env": "LLM_API_KEY",
            "prefer_ipv4": True,
            "model": "qwen-test",
        },
        "decider": {},
    }
    decider = resolve_decider(config)
    assert decider["api_key_env"] == "LLM_API_KEY"
    assert decider["prefer_ipv4"] is True
    assert decider["base_url"] == "https://api.example.test/v1"

    client = make_brain(decider, role="decider")
    assert isinstance(client, OpenAICompatBrain)
    assert client._client.headers.get("authorization") == "Bearer sk-both-check-secret"
    transport = client._client._transport
    assert isinstance(transport, httpx.HTTPTransport)
    assert transport._pool._local_address == "0.0.0.0"


def test_redact_secrets_and_config_show_mask_literal_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw = {
        "brain": {
            "runtime": "openai",
            "base_url": "https://api.example.test/v1",
            "api_key": "sk-super-secret",
            "api_key_env": "LLM_API_KEY",
            "model": "qwen-test",
        },
        "eyes": {"api_key": "sk-eyes-secret"},
    }
    masked = redact_secrets(raw)
    assert masked["brain"]["api_key"] == "***"
    assert masked["brain"]["api_key_env"] == "LLM_API_KEY"
    assert masked["eyes"]["api_key"] == "***"
    assert raw["brain"]["api_key"] == "sk-super-secret"

    monkeypatch.setattr(cli, "load_config", lambda: raw)
    result = CliRunner().invoke(cli.app, ["config", "show"])
    assert result.exit_code == 0
    assert "sk-super-secret" not in result.stdout
    assert "sk-eyes-secret" not in result.stdout
    assert 'api_key = "***"' in result.stdout
    assert 'api_key_env = "LLM_API_KEY"' in result.stdout


@pytest.mark.parametrize("use_env", [False, True])
def test_encoded_secret_forms_redacted_in_errors_and_logs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, use_env: bool
) -> None:
    """JSON-escaped (\\/) and percent-encoded (%2F/%2B/%3D) base64-like keys are redacted."""
    secret = "sk-test/abc+def=="
    json_escaped = r"sk-test\/abc+def=="
    pct_upper = "sk-test%2Fabc%2Bdef%3D%3D"
    pct_lower = "sk-test%2fabc%2bdef%3d%3d"
    fake_log = tmp_path / "last-run.log"
    monkeypatch.setattr(report, "log_path", lambda: fake_log)
    monkeypatch.setattr(cli, "log_path", lambda: fake_log)

    brain_cfg: dict[str, object] = {
        "runtime": "openai",
        "base_url": "https://api.example.test/v1",
        "model": "qwen-test",
    }
    if use_env:
        monkeypatch.setenv("TEST_ENCODED_KEY", secret)
        brain_cfg["api_key_env"] = "TEST_ENCODED_KEY"
    else:
        brain_cfg["api_key"] = secret

    config = {"profile": "balanced", "planner": "decision", "brain": brain_cfg}
    monkeypatch.setattr(cli, "load_config", lambda: config)

    # Return plain text (not parsed JSON) so the literal `\/` survives error_text(), alongside
    # uppercase and lowercase percent-encoded forms.
    echoed_body = f"echoed json={json_escaped} upper={pct_upper} lower={pct_lower} raw={secret}"

    def echo_encoded(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text=echoed_body)

    brain = make_brain(brain_cfg, role="brain", transport=httpx.MockTransport(echo_encoded))
    bus = EventBus()
    with report.logged_run(bus, "Click Submit", config):
        with pytest.raises(ProviderError) as exc_info:
            brain.step([{"role": "user", "content": "hi"}], [])
        err_str = str(exc_info.value)
        err_repr = repr(exc_info.value)
        for leaked in (secret, json_escaped, pct_upper, pct_lower):
            assert leaked not in err_str
            assert leaked not in err_repr
        bus.emit("error", error=err_str)
        bus.emit("error", error=f"raw bus {echoed_body}")

    log_text = fake_log.read_text(encoding="utf-8")
    cli_out = CliRunner().invoke(cli.app, ["logs"]).stdout
    for output in (log_text, cli_out):
        for leaked in (secret, json_escaped, pct_upper, pct_lower):
            assert leaked not in output
        assert "***" in output


def test_short_placeholder_key_redacts_whole_tokens_without_corrupting_words(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Short keys like 'x' or 'a' must redact standalone tokens without mangling ordinary words."""
    fake_log = tmp_path / "last-run.log"
    monkeypatch.setattr(report, "log_path", lambda: fake_log)
    monkeypatch.setattr(cli, "log_path", lambda: fake_log)

    config = {
        "profile": "balanced",
        "planner": "decision",
        "brain": {
            "runtime": "openai",
            "base_url": "https://api.example.test/v1",
            "api_key": "x",
            "model": "qwen-test",
        },
    }
    monkeypatch.setattr(cli, "load_config", lambda: config)

    def echo_short(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            500,
            json={"error": {"message": "proxy exited for Bearer x (key=x)"}},
        )

    brain = make_brain(config["brain"], role="brain", transport=httpx.MockTransport(echo_short))
    bus = EventBus()
    with report.logged_run(bus, "Click next", config):
        with pytest.raises(ProviderError) as exc_info:
            brain.step([{"role": "user", "content": "hi"}], [])
        err_text = str(exc_info.value)
        assert "proxy exited" in err_text
        assert "Bearer ***" in err_text
        assert "key=***" in err_text
        bus.emit("error", error=err_text)

    log_text = fake_log.read_text(encoding="utf-8")
    assert "proxy exited" in log_text
    assert "Click next" in log_text
    assert "Bearer ***" in log_text
    assert "key=***" in log_text

    # Also check single-letter 'a' against ordinary text like "gateway alpha".
    from localdive.config import redact_text

    assert redact_text("gateway alpha: Bearer a (key=a)", ["a"]) == (
        "gateway alpha: Bearer *** (key=***)"
    )
