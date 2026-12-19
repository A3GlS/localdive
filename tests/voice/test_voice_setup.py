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


@pytest.mark.parametrize(
    ("config", "expected_stt", "expected_tts", "expected_lang"),
    [
        ({}, "stt-moonshine-tiny-en", "tts-kokoro-en", ""),
        ({"language": "en-US"}, "stt-moonshine-tiny-en", "tts-kokoro-en", "en"),
        (
            {"language": "de", "profile": "balanced"},
            "stt-parakeet-tdt-0.6b-v3",
            "tts-supertonic-3",
            "de",
        ),
        ({"language": "de-DE", "profile": "tiny"}, "stt-whisper-tiny", "tts-supertonic-3", "de"),
        ({"language": "tr", "profile": "balanced"}, "stt-whisper-base", "tts-supertonic-3", "tr"),
        ({"language": "zh-CN", "profile": "balanced"}, "stt-sense-voice", "tts-kokoro-en", "zh"),
        (
            {"language": "auto", "profile": "balanced"},
            "stt-parakeet-tdt-0.6b-v3",
            "tts-kokoro-en",
            "auto",
        ),
        (
            {"language": "de", "listen": {"model": "light"}, "reply": {"model": "multilingual"}},
            "stt-whisper-tiny",
            "tts-supertonic-3",
            "de",
        ),
        (
            {"language": "tr", "listen": {"model": "accurate"}},
            "stt-whisper-base",
            "tts-supertonic-3",
            "tr",
        ),
    ],
)
def test_language_config_selects_matching_multilingual_voice_models(
    installed: set[str],
    config: dict[str, Any],
    expected_stt: str,
    expected_tts: str,
    expected_lang: str,
) -> None:
    from localdive.config import resolve_voice

    resolved = resolve_voice(config)
    assert resolved == {"language": expected_lang, "stt": expected_stt, "tts": expected_tts}

    installed.update({"vad-silero", "lexicon-en-us", "tn-en"})
    assert [info.key for info in VoiceSetup(config).missing()] == [expected_stt, expected_tts]


def test_speaker_and_recognizer_forward_resolved_language(
    installed: set[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    installed.update({"stt-parakeet-tdt-0.6b-v3", "vad-silero", "tts-supertonic-3"})
    tts_calls: list[dict[str, Any]] = []
    stt_calls: list[dict[str, Any]] = []

    def make_tts(settings: dict[str, Any], **options: Any) -> object:
        tts_calls.append({"settings": settings, **options})
        return object()

    def load_stt(key: str, **options: Any) -> object:
        stt_calls.append({"key": key, **options})
        return object()

    fake_modules(monkeypatch, make_tts=make_tts)
    monkeypatch.setitem(sys.modules, "localdive.voice.stt", SimpleNamespace(load_stt=load_stt))
    monkeypatch.setitem(
        sys.modules, "localdive.voice.vad", SimpleNamespace(SpeechDetector=lambda _path: object())
    )
    monkeypatch.setattr(models, "ensure_model", lambda key, **_: key)

    voice = VoiceSetup({"language": "de", "profile": "balanced", "reply": {"voice_name": "M1"}})
    voice.speaker()
    voice._load_recognizer()

    assert tts_calls[0]["key"] == "tts-supertonic-3"
    assert tts_calls[0]["voice"] == "M1"
    assert tts_calls[0]["language"] == "de"
    assert "num_threads" not in tts_calls[0]
    assert stt_calls[0]["key"] == "stt-parakeet-tdt-0.6b-v3"
    assert stt_calls[0]["language"] == "de"
    assert "num_threads" not in stt_calls[0]


def test_default_english_path_keeps_single_thread(
    installed: set[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    installed.update(ALL)
    tts_calls: list[dict[str, Any]] = []
    stt_calls: list[dict[str, Any]] = []

    fake_modules(monkeypatch, make_tts=lambda settings, **opts: tts_calls.append(opts) or object())
    monkeypatch.setitem(
        sys.modules,
        "localdive.voice.stt",
        SimpleNamespace(load_stt=lambda key, **opts: stt_calls.append(opts) or object()),
    )
    monkeypatch.setitem(
        sys.modules,
        "localdive.voice.vad",
        SimpleNamespace(SpeechDetector=lambda _path: object()),
    )
    monkeypatch.setattr(models, "ensure_model", lambda key, **_: key)

    for cfg in ({}, {"language": "en"}):
        voice = VoiceSetup(cfg)
        voice.speaker()
        voice._load_recognizer()
    assert all(call.get("num_threads", 1) == 1 for call in tts_calls)
    assert all(call.get("num_threads", 1) == 1 for call in stt_calls)


@pytest.mark.parametrize(
    ("config", "expected_stt"),
    [
        ({"language": "zz", "profile": "tiny"}, "stt-whisper-tiny"),
        ({"language": "zz", "profile": "balanced"}, "stt-whisper-base"),
        ({"language": "zz", "listen": {"model": "light"}}, "stt-whisper-tiny"),
        ({"language": "zz", "listen": {"model": "accurate"}}, "stt-whisper-base"),
    ],
)
def test_bad_language_code_falls_back_to_whisper_autodetect(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Any,
    config: dict[str, Any],
    expected_stt: str,
) -> None:
    """An unsupported language code must not reach sherpa-onnx Whisper raw (would exit -1)."""
    from localdive.config import resolve_voice
    from localdive.voice import stt as voice_stt

    resolved = resolve_voice(config)
    assert resolved["stt"] == expected_stt
    assert resolved["tts"] == models.DEFAULT_TTS

    for name in ("encoder.int8.onnx", "decoder.int8.onnx", "tokens.txt"):
        (tmp_path / name).write_bytes(b"x")
    captured: dict[str, Any] = {}

    class FakeOfflineRecognizer:
        @classmethod
        def from_whisper(cls, **kwargs: Any) -> object:
            captured.update(kwargs)
            return object()

    monkeypatch.setattr(
        voice_stt,
        "sherpa_onnx",
        SimpleNamespace(OfflineRecognizer=FakeOfflineRecognizer),
    )
    voice_stt.build_recognizer(models.get(resolved["stt"]), tmp_path, language=resolved["language"])
    assert captured["language"] == ""


def test_models_toml_voice_presets_match_code_fallbacks_and_drive_resolve_voice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Catch drift between models.toml [voice.*] tables and config.py / voice/models.py defaults."""
    from importlib.resources import files

    import tomllib

    from localdive import config as config_mod

    with files("localdive").joinpath("models.toml").open("rb") as handle:
        toml_data = tomllib.load(handle)

    voice_table = toml_data["voice"]
    assert voice_table["stt"]["light"]["model"] == models.DEFAULT_STT_MULTILINGUAL_LIGHT
    assert voice_table["stt"]["accurate"]["model"] == models.DEFAULT_STT_MULTILINGUAL_ACCURATE
    assert voice_table["stt"]["accurate"]["fallback"] == models.DEFAULT_STT_MULTILINGUAL_FALLBACK
    assert voice_table["tts"]["multilingual"]["model"] == models.DEFAULT_TTS_MULTILINGUAL

    # Also verify resolve_voice actually reads available_voice_presets() from TOML.
    monkeypatch.setattr(
        config_mod,
        "available_voice_presets",
        lambda: {
            "stt": {
                "light": {"model": "stt-whisper-base"},
                "accurate": {
                    "model": "stt-parakeet-tdt-0.6b-v3",
                    "fallback": "stt-whisper-tiny",
                },
            },
            "tts": {"multilingual": {"model": "tts-supertonic-3"}},
        },
    )
    assert config_mod.resolve_voice({"language": "de", "profile": "tiny"})["stt"] == (
        "stt-whisper-base"
    )
    assert config_mod.resolve_voice({"language": "tr", "profile": "balanced"})["stt"] == (
        "stt-whisper-tiny"
    )
