from __future__ import annotations

import sys
import threading
from types import SimpleNamespace
from typing import Any

import pytest

from localdive.voice import models
from localdive.voice import setup as voice_setup
from localdive.voice.setup import VoiceSetup, VoiceUnavailable


@pytest.fixture
def installed(monkeypatch: pytest.MonkeyPatch) -> set[str]:
    """Registry keys that count as downloaded. All packages are there."""
    keys: set[str] = set()
    monkeypatch.setattr(voice_setup.importlib.util, "find_spec", lambda name: object())
    monkeypatch.setattr(
        models, "model_path", lambda key, cache=None: "somewhere" if key in keys else None
    )
    return keys


ALL = {"stt-moonshine-tiny-en", "vad-silero", "tts-kokoro-en", "lexicon-en-us", "tn-en"}


def test_a_missing_package_is_named_with_the_way_to_get_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        voice_setup.importlib.util,
        "find_spec",
        lambda name: None if name == "sherpa_onnx" else object(),
    )
    with pytest.raises(VoiceUnavailable, match="sherpa_onnx is not installed") as info:
        VoiceSetup({}).missing()
    assert info.value.code == "voice_package"
    assert "localdive#install" in str(info.value)


def test_missing_models_follow_the_configuration(installed: set[str]) -> None:
    installed.update({"vad-silero", "lexicon-en-us", "tn-en"})
    assert [info.key for info in VoiceSetup({}).missing()] == [
        "stt-moonshine-tiny-en",
        "tts-kokoro-en",
    ]
    config = {"listen": {"model": "stt-sense-voice"}, "reply": {"model": "tts-piper-amy"}}
    assert [info.key for info in VoiceSetup(config).missing()] == [
        "stt-sense-voice",
        "tts-piper-amy",
    ]
    assert [info.key for info in VoiceSetup(config).missing(["reply"])] == ["tts-piper-amy"]


def test_voxcpm_needs_no_model_of_ours_to_speak(installed: set[str]) -> None:
    assert VoiceSetup({"tts": {"engine": "voxcpm"}}).missing(["reply"]) == []


def test_using_a_part_without_its_models_names_them_and_the_command(installed: set[str]) -> None:
    voice = VoiceSetup({})
    for use in (voice.speaker, lambda: voice.hear(1)):
        with pytest.raises(VoiceUnavailable, match="localdive models pull voice") as info:
            use()
        assert info.value.code == "voice_models"
    assert "Moonshine tiny" in str(info.value)


def test_download_reports_the_bytes_of_each_model(
    installed: set[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def ensure_model(key: str, *, progress: Any) -> None:
        progress(key, 5, 10)
        installed.add(key)

    monkeypatch.setattr(models, "ensure_model", ensure_model)
    events: list[dict[str, Any]] = []
    voice = VoiceSetup({})
    voice.download(on_model=events.append)
    assert voice.missing() == []
    assert events[0] == {
        "role": "listen",
        "model": "Moonshine tiny, English, quantized",
        "phase": "download",
        "done": 5,
        "total": 10,
    }
    assert events[-1]["role"] == "reply"


def test_a_failed_download_says_why(installed: set[str], monkeypatch: pytest.MonkeyPatch) -> None:
    def ensure_model(key: str, *, progress: Any) -> None:
        raise models.ModelError("connection reset")

    monkeypatch.setattr(models, "ensure_model", ensure_model)
    with pytest.raises(VoiceUnavailable, match="connection reset.*Check the connection") as info:
        VoiceSetup({}).download()
    assert info.value.code == "voice_download"
    assert info.value.values == {
        "models": "Moonshine tiny, English, quantized",
        "reason": "connection reset",
    }


def fake_modules(monkeypatch: pytest.MonkeyPatch, **tts: Any) -> None:
    """Stand-ins for the modules that import sherpa-onnx."""
    monkeypatch.setitem(sys.modules, "localdive.voice.tts", SimpleNamespace(**tts))


def test_the_voice_is_loaded_once_and_reports_it(
    installed: set[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    installed.update(ALL)
    made: list[dict[str, Any]] = []

    def make_tts(settings: dict[str, Any], **options: Any) -> object:
        made.append({"settings": settings, **options})
        return object()

    fake_modules(monkeypatch, make_tts=make_tts)
    events: list[dict[str, Any]] = []
    voice = VoiceSetup({"reply": {"voice_name": "af_sky", "output_device": 3}})
    speaker = voice.speaker(events.append)
    assert voice.speaker(events.append) is speaker
    assert [(event["role"], event["phase"]) for event in events] == [
        ("reply", "loading"),
        ("reply", "ready"),
    ]
    assert len(made) == 1
    assert (made[0]["key"], made[0]["voice"]) == ("tts-kokoro-en", "af_sky")
    assert made[0]["player"].device == 3


def test_a_damaged_model_says_what_to_delete(
    installed: set[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    installed.update(ALL)

    def make_tts(settings: dict[str, Any], **options: Any) -> object:
        raise RuntimeError("protobuf parsing failed")

    fake_modules(monkeypatch, make_tts=make_tts)
    events: list[dict[str, Any]] = []
    with pytest.raises(VoiceUnavailable, match="protobuf parsing failed") as info:
        VoiceSetup({}).speaker(events.append)
    assert str(models.cache_root()) in str(info.value)
    assert info.value.code == "voice_broken"
    assert info.value.values == {
        "models": "Kokoro v0.19, English, int8, 11 voices",
        "reason": "protobuf parsing failed",
        "folder": str(models.cache_root()),
    }
    assert events[-1]["phase"] == "failed"


class FakeListener:
    def __init__(self, on_event: Any, script: list[tuple[str, Any]]) -> None:
        self.closed = False
        threading.Thread(target=lambda: [on_event(*event) for event in script]).start()

    def close(self) -> None:
        self.closed = True


@pytest.mark.parametrize(
    ("script", "text"),
    [
        ([("level", 0.1), ("start", 0.1), ("final", "open the mail")], "open the mail"),
        ([("start", 0.1), ("final", ""), ("start", 0.1), ("final", "yes")], "yes"),
        ([("level", 0.0)], ""),
    ],
)
def test_hear_returns_the_first_sentence(
    installed: set[str],
    monkeypatch: pytest.MonkeyPatch,
    script: list[tuple[str, Any]],
    text: str,
) -> None:
    voice = VoiceSetup({})
    made: list[FakeListener] = []

    def listener(on_event: Any) -> FakeListener:
        made.append(FakeListener(on_event, script))
        return made[0]

    monkeypatch.setattr(voice, "listener", listener)
    assert voice.hear(0.3) == text
    assert made[0].closed
