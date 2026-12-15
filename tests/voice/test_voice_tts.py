from types import SimpleNamespace

import numpy as np
import pytest

from localdive.voice import tts as tts_module
from localdive.voice.models import ModelInfo
from localdive.voice.tts import (
    SherpaTTS,
    TTSError,
    build_tts,
    sherpa_major,
    stop_value,
    voice_sid,
)


class Config:
    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs


class FakeTtsConfig(Config):
    valid = True

    def validate(self) -> bool:
        return self.valid


class FakeSynth:
    stop_return = 0
    chunks = (np.ones(100, dtype=np.float32), np.ones(200, dtype=np.float32))
    error: Exception | None = None
    after_first_chunk = None

    def __init__(self, config: Config) -> None:
        self.config = config
        self.sample_rate = 24_000
        self.calls: list[tuple[str, int, float]] = []

    def generate(self, text: str, sid: int = 0, speed: float = 1.0, callback=None) -> None:
        self.calls.append((text, sid, speed))
        if FakeSynth.error is not None:
            raise FakeSynth.error
        for index, chunk in enumerate(FakeSynth.chunks):
            if callback is None:
                continue
            if callback(chunk, (index + 1) / len(FakeSynth.chunks)) == FakeSynth.stop_return:
                break
            if index == 0 and FakeSynth.after_first_chunk is not None:
                FakeSynth.after_first_chunk()


class FakePlayer:
    def __init__(self) -> None:
        self.items: list[tuple[np.ndarray, int]] = []
        self.begins = 0
        self.ends = 0
        self.drains = 0
        self.stops = 0

    def begin(self) -> None:
        self.begins += 1

    def enqueue(self, samples: np.ndarray, sample_rate: int) -> None:
        self.items.append((samples, sample_rate))

    def end(self) -> None:
        self.ends += 1

    def drain(self, should_stop=None) -> None:
        self.drains += 1

    def stop(self) -> None:
        self.stops += 1


@pytest.fixture(autouse=True)
def reset_synth() -> None:
    FakeSynth.stop_return = 0
    FakeSynth.error = None
    FakeSynth.after_first_chunk = None


@pytest.fixture
def fake_sherpa(monkeypatch: pytest.MonkeyPatch) -> dict[str, type]:
    classes = {
        "OfflineTtsModelConfig": Config,
        "OfflineTtsKokoroModelConfig": Config,
        "OfflineTtsVitsModelConfig": Config,
        "OfflineTtsConfig": FakeTtsConfig,
    }
    monkeypatch.setattr(tts_module, "sherpa_onnx", SimpleNamespace(**classes, OfflineTts=FakeSynth))
    FakeTtsConfig.valid = True
    return classes


def info(engine: str) -> ModelInfo:
    return ModelInfo(
        key="m",
        kind="tts",
        name="m",
        url="https://x/m.tar.bz2",
        size=1,
        sha256=None,
        license="MIT",
        engine=engine,
    )


def kokoro_dir(root) -> None:
    (root / "espeak-ng-data").mkdir(parents=True)
    (root / "voices.bin").write_bytes(b"v")
    for name in ("model.onnx", "model.int8.onnx", "tokens.txt"):
        (root / name).write_bytes(b"x")


# ---------------------------------------------------------------- version handling


@pytest.mark.parametrize(
    ("module", "expected"),
    [
        (SimpleNamespace(__version__="2.0.4"), 2),
        (SimpleNamespace(__version__="1.13.8"), 1),
        (SimpleNamespace(version="1.11.5"), 1),
        (SimpleNamespace(version="2.0.0"), 2),
    ],
)
def test_sherpa_major_reads_the_version_attribute(module: SimpleNamespace, expected: int) -> None:
    assert sherpa_major(module) == expected


def test_sherpa_major_falls_back_to_package_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tts_module.importlib.metadata, "version", lambda name: "1.13.0")

    assert sherpa_major(SimpleNamespace()) == 1


def test_sherpa_major_rejects_garbage() -> None:
    with pytest.raises(TTSError, match="cannot read"):
        sherpa_major(SimpleNamespace(__version__="unknown"))


def test_the_stop_value_flips_between_major_versions() -> None:
    assert stop_value(1) == 1
    assert stop_value(2) == 0


# ---------------------------------------------------------------- speak


@pytest.mark.parametrize("major", [1, 2])
def test_speak_streams_every_chunk_to_the_player(major: int) -> None:
    FakeSynth.stop_return = stop_value(major)
    synth = FakeSynth(Config())
    player = FakePlayer()
    wrapper = SherpaTTS(synth, player=player, sid=3, speed=1.2, major=major)

    wrapper.speak("  Hello there  ")

    assert synth.calls == [("Hello there", 3, 1.2)]
    assert [rate for _, rate in player.items] == [24_000, 24_000]
    assert [samples.size for samples, _ in player.items] == [100, 200]
    assert (player.begins, player.ends, player.drains) == (1, 1, 1)


@pytest.mark.parametrize("major", [1, 2])
def test_stop_during_synthesis_keeps_earlier_chunks_only(major: int) -> None:
    FakeSynth.stop_return = stop_value(major)
    synth = FakeSynth(Config())
    player = FakePlayer()
    wrapper = SherpaTTS(synth, player=player, major=major)
    FakeSynth.after_first_chunk = wrapper.stop

    wrapper.speak("A long sentence")

    assert [samples.size for samples, _ in player.items] == [100]
    assert player.stops == 1

    FakeSynth.after_first_chunk = None
    wrapper.speak("And again")
    assert [samples.size for samples, _ in player.items] == [100, 100, 200]


def test_empty_text_does_nothing() -> None:
    synth = FakeSynth(Config())
    player = FakePlayer()

    SherpaTTS(synth, player=player).speak("   ")

    assert synth.calls == []
    assert player.begins == 0


def test_synthesis_errors_reach_the_caller() -> None:
    FakeSynth.error = RuntimeError("onnx failed")
    wrapper = SherpaTTS(FakeSynth(Config()), player=FakePlayer())

    with pytest.raises(TTSError, match="onnx failed"):
        wrapper.speak("hello")


def test_sample_rate_comes_from_the_synthesizer() -> None:
    assert SherpaTTS(FakeSynth(Config()), player=FakePlayer()).sample_rate == 24_000


# ---------------------------------------------------------------- builders


def test_kokoro_config_uses_int8_lexicon_and_espeak_fallback(fake_sherpa, tmp_path) -> None:
    kokoro_dir(tmp_path / "model")
    (tmp_path / "lex.txt").write_text("word w ER0 D")
    tn = tmp_path / "english_tn.fst"
    tn.write_bytes(b"f")

    synth = build_tts(
        info("kokoro"),
        tmp_path / "model",
        lexicon=tmp_path / "lex.txt",
        text_normalisation=tn,
        num_threads=3,
    )

    model = synth.config.kwargs["model"]
    assert model.kwargs["num_threads"] == 3
    assert model.kwargs["kokoro"].kwargs == {
        "model": str(tmp_path / "model" / "model.int8.onnx"),
        "voices": str(tmp_path / "model" / "voices.bin"),
        "tokens": str(tmp_path / "model" / "tokens.txt"),
        "lexicon": str(tmp_path / "lex.txt"),
        "data_dir": str(tmp_path / "model" / "espeak-ng-data"),
    }
    assert synth.config.kwargs["rule_fsts"] == str(tn)


def test_vits_config(fake_sherpa, tmp_path) -> None:
    (tmp_path / "espeak-ng-data").mkdir()
    for name in ("en_US-amy-low.onnx", "tokens.txt"):
        (tmp_path / name).write_bytes(b"x")

    synth = build_tts(info("vits"), tmp_path, lexicon=tmp_path / "missing.txt")

    assert synth.config.kwargs["model"].kwargs["vits"].kwargs == {
        "model": str(tmp_path / "en_US-amy-low.onnx"),
        "tokens": str(tmp_path / "tokens.txt"),
        "lexicon": "",
        "data_dir": str(tmp_path / "espeak-ng-data"),
    }
    assert synth.config.kwargs["rule_fsts"] == ""


def test_invalid_config_and_unknown_engine_are_rejected(fake_sherpa, tmp_path) -> None:
    kokoro_dir(tmp_path)
    FakeTtsConfig.valid = False
    with pytest.raises(TTSError, match="rejected"):
        build_tts(info("kokoro"), tmp_path)
    FakeTtsConfig.valid = True

    with pytest.raises(TTSError, match="unknown TTS engine"):
        build_tts(info("matcha"), tmp_path)


def test_constructor_failure_becomes_a_tts_error(fake_sherpa, monkeypatch, tmp_path) -> None:
    kokoro_dir(tmp_path)

    def explode(config: Config) -> None:
        raise RuntimeError("cannot open model")

    monkeypatch.setattr(tts_module.sherpa_onnx, "OfflineTts", explode)
    with pytest.raises(TTSError, match="cannot open model"):
        build_tts(info("kokoro"), tmp_path)


def test_missing_voice_model_file_is_reported(fake_sherpa, tmp_path) -> None:
    (tmp_path / "tokens.txt").write_bytes(b"x")

    with pytest.raises(TTSError, match="no file matches model"):
        build_tts(info("kokoro"), tmp_path)


# ---------------------------------------------------------------- voices


def test_kokoro_v0_19_voice_names_map_to_speaker_ids(tmp_path) -> None:
    assert voice_sid(tmp_path, "kokoro", "af", 0) == 0
    assert voice_sid(tmp_path, "kokoro", "am_michael", 0) == 6
    assert voice_sid(tmp_path, "kokoro", "bm_lewis", 0) == 10
    assert voice_sid(tmp_path, "kokoro", None, 4) == 4


def test_voices_directory_maps_names_in_sorted_order(tmp_path) -> None:
    (tmp_path / "voices").mkdir()
    for name in ("zf_xiaobei", "bf_emma", "af_heart"):
        (tmp_path / "voices" / f"{name}.bin").write_bytes(b"")

    assert voice_sid(tmp_path, "kokoro", "af_heart", 0) == 0
    assert voice_sid(tmp_path, "kokoro", "zf_xiaobei", 0) == 2


def test_unknown_voice_is_rejected(tmp_path) -> None:
    with pytest.raises(TTSError, match="unknown voice 'not_a_voice'"):
        voice_sid(tmp_path, "kokoro", "not_a_voice", 0)
