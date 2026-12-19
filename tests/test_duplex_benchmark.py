import json
import queue
import time

import pytest
from typer.testing import CliRunner

from localdive.benchmark.duplex import (
    METRICS,
    fake_run,
    measure,
    percentile90,
    result,
    stamp,
    summary,
)
from localdive.benchmark.live import collect, set_muted
from localdive.cli import app
from localdive.session.events import Event


def stamps(events):
    return [s for e in events if (s := stamp(e)) is not None]


def test_fake_run_separates_warmup_and_measured():
    report = fake_run(2, 3)
    assert len(report["warmup"]["attempts"]) == 6
    assert len(report["measured"]["attempts"]) == 9
    for name in METRICS:
        row = report["measured"]["summary"][name]
        assert row["count"] == 3
        assert row["failed"] == row["timeouts"] == 0
    assert report["measured"]["summary"][METRICS[0]]["median_ms"] >= 0
    assert report["measured"]["summary"][METRICS[2]]["p90_ms"] >= 0


def test_fake_run_measures_session_delays(monkeypatch):
    from localdive.benchmark import simulated

    original = simulated._Backend.route

    def slow_route(self, text, shot=None):
        time.sleep(0.12)
        return original(self, text, shot)

    monkeypatch.setattr(simulated._Backend, "route", slow_route)
    report = fake_run(0, 1)
    # Windows' monotonic clock can have a coarser resolution than sleep.
    assert report["measured"]["summary"][METRICS[4]]["median_ms"] >= 90


def test_fake_run_reports_backend_failure(monkeypatch):
    from localdive.benchmark import simulated

    def fail(self, text, shot=None):
        raise RuntimeError("backend unavailable")

    monkeypatch.setattr(simulated._Backend, "route", fail)
    report = fake_run(0, 1)
    assert all(a["status"] == "failed" for a in report["measured"]["attempts"])
    assert report["measured"]["summary"][METRICS[1]]["count"] == 0
    assert report["measured"]["summary"][METRICS[2]]["count"] == 0
    assert report["measured"]["summary"][METRICS[4]]["count"] == 0


def test_correlates_ids_and_ignores_unrelated_events():
    events = [
        Event("input_audio.speech_stopped", {"item_id": "a"}, 1),
        Event("transcript.final", {"item_id": "b"}, 2),
        Event("response.created", {"item_id": "a", "response_id": "r"}, 3),
        Event("response.text.delta", {"response_id": "other"}, 4),
        Event("computer.commands", {"response_id": "r", "commands": [{"id": "c"}]}, 5),
        Event("computer.command.results", {"response_id": "other", "results": [{"id": "c"}]}, 6),
        Event("response.done", {"response_id": "other"}, 7),
        Event("response.done", {"response_id": "r", "status": "failed"}, 8),
    ]
    assert measure(stamps(events)) == {}


def test_report_discards_content_and_keeps_failures_and_timeouts():
    secret = "private prompt transcript screenshot"
    events = stamps(
        [
            Event("input_audio.speech_stopped", {"item_id": "i", "audio": secret}, 1),
            Event("transcript.final", {"item_id": "i", "text": secret}, 2),
            Event("error", {"message": secret}, 3),
        ]
    )
    attempt = result("answer", events, "failed")
    timeout = result("answer", [], "timeout")
    encoded = json.dumps([attempt, timeout])
    assert secret not in encoded
    rows = summary([attempt, timeout])
    assert rows[METRICS[0]]["count"] == 1
    assert rows[METRICS[1]]["failed"] == 1
    assert rows[METRICS[1]]["timeouts"] == 1


def test_percentile_interpolates():
    assert percentile90([10, 20, 30]) == pytest.approx(28)
    assert percentile90([4]) == 4


def test_live_collector_waits_for_correlated_response():
    subscriber = queue.SimpleQueue()
    subscriber.put(Event("response.done", {"response_id": "old"}, 0))
    for event in [
        Event("input_audio.speech_started", {"item_id": "i"}, 1),
        Event("input_audio.speech_stopped", {"item_id": "i"}, 2),
        Event("transcript.final", {"item_id": "i"}, 3),
        Event("response.created", {"item_id": "i", "response_id": "r", "route": "answer"}, 4),
        Event("response.text.delta", {"response_id": "r"}, 5),
        Event("response.done", {"response_id": "r", "status": "completed"}, 6),
    ]:
        subscriber.put(event)
    attempt = collect(subscriber, "answer", 1)
    assert attempt["status"] == "completed"
    assert all(m["status"] == "ok" for m in attempt["metrics"].values())


def test_live_collector_records_timeout_and_error():
    subscriber = queue.SimpleQueue()
    assert collect(subscriber, "action", 0.01)["status"] == "timeout"
    subscriber.put(Event("error", {"message": "private"}))
    attempt = collect(subscriber, "action", 1)
    assert attempt["status"] == "failed"
    assert "private" not in json.dumps(attempt)


def test_mute_waits_for_current_session_acknowledgement():
    subscriber = queue.SimpleQueue()
    subscriber.put(Event("session.state", {"mic_muted": True}, 0))

    class Session:
        def set_mic_muted(self, muted):
            subscriber.put(Event("session.state", {"mic_muted": muted}))

    set_muted(Session(), subscriber, True)
    assert subscriber.empty()


def test_live_interrupt_waits_for_interrupting_utterance():
    subscriber = queue.SimpleQueue()
    for event in [
        Event("input_audio.speech_started", {"item_id": "i"}, 1),
        Event("input_audio.speech_stopped", {"item_id": "i"}, 2),
        Event("response.created", {"item_id": "i", "response_id": "r", "route": "answer"}, 3),
        Event("response.audio.started", {"response_id": "r"}, 4),
        Event("input_audio.speech_started", {"item_id": "j"}, 5),
        Event("response.audio.stopped", {"response_id": "r", "reason": "interrupted"}, 6),
        Event("response.done", {"response_id": "r", "status": "completed"}, 6.5),
        Event("input_audio.speech_stopped", {"item_id": "j"}, 7),
        Event("transcript.final", {"item_id": "j", "text": "private"}, 8),
    ]:
        subscriber.put(event)
    attempt = collect(subscriber, "interrupt", 1)
    assert attempt["status"] == "completed"
    assert attempt["metrics"][METRICS[3]]["ms"] == 1000
    assert subscriber.empty()
    assert "private" not in json.dumps(attempt)


def test_terminal_commands_are_not_action_samples():
    events = stamps(
        [
            Event(
                "computer.commands",
                {"response_id": "r", "commands": [{"id": "c", "kind": "done"}]},
                1,
            ),
            Event("computer.command.results", {"response_id": "r", "results": [{"id": "c"}]}, 2),
        ]
    )
    assert METRICS[2] not in measure(events)


def test_live_start_failure_writes_report(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("missing model")

    monkeypatch.setattr("localdive.benchmark.live.live_run", fail)
    output = tmp_path / "failure.json"
    result = CliRunner().invoke(app, ["benchmark", "duplex", "--real", "--output", str(output)])
    assert result.exit_code == 1
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["startup_error"] == "session_start_failed"
    assert "missing model" not in json.dumps(report)


def test_cli_writes_report_and_table(tmp_path):
    output = tmp_path / "report.json"
    result = CliRunner().invoke(
        app,
        [
            "benchmark",
            "duplex",
            "--warmup",
            "0",
            "--runs",
            "2",
            "--output",
            str(output),
        ],
    )
    assert result.exit_code == 0, result.output
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["mode"] == "fake"
    assert report["measured"]["summary"][METRICS[0]]["count"] == 2
    assert "Median ms" in result.output
    assert "p90 ms" in result.output


@pytest.mark.parametrize(
    ("overrides", "expected_stt", "expected_tts"),
    [
        ({"language": "de", "profile": "balanced"}, "stt-parakeet-tdt-0.6b-v3", "tts-supertonic-3"),
        (
            {"language": "de", "profile": "balanced", "listen": {"model": "light"}},
            "stt-whisper-tiny",
            "tts-supertonic-3",
        ),
    ],
)
def test_live_run_reports_resolved_multilingual_voice_models(
    monkeypatch, overrides, expected_stt, expected_tts
):
    from localdive import api
    from localdive import config as config_mod
    from localdive.benchmark import live as live_mod
    from localdive.session import duplex as duplex_mod
    from localdive.session.events import EventBus
    from localdive.voice import models

    class StubSession:
        def __init__(self) -> None:
            self.bus = EventBus()

        def start(self) -> None:
            pass

        def stop(self) -> None:
            pass

        def set_mic_muted(self, muted: bool) -> None:
            self.bus.publish(Event("session.state", {"mic_muted": muted}))

        def cancel(self) -> None:
            pass

    cfg = config_mod.profile_config("balanced")
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(cfg.get(key), dict):
            cfg[key] = {**cfg[key], **value}
        else:
            cfg[key] = value

    monkeypatch.setattr(config_mod, "load_config", lambda: cfg)
    monkeypatch.setattr(api, "configure", lambda _cfg: None)
    monkeypatch.setattr(duplex_mod, "create_local_session", lambda *_a, **_kw: StubSession())

    data = live_mod.live_run(warmup=0, runs=0, timeout=0.1, notify=lambda _msg: None)
    assert data["session_voice_models"] == {
        "stt": expected_stt,
        "tts": expected_tts,
        "vad": models.DEFAULT_VAD,
    }
    assert data["voice_model_sha256"] == {
        "stt": models.MODELS[expected_stt].sha256,
        "tts": models.MODELS[expected_tts].sha256,
        "vad": models.MODELS[models.DEFAULT_VAD].sha256,
    }
