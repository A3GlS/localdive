import queue
import threading
import time
from types import SimpleNamespace

import numpy as np
import pytest

from localdive.voice import tts as tts_module
from localdive.voice.models import ModelInfo
from localdive.voice.tts import (
    SherpaTTS,
    TTSError,
    build_tts,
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
            if callback(chunk, (index + 1) / len(FakeSynth.chunks)) == 0:
                break
            if index == 0 and FakeSynth.after_first_chunk is not None:
                FakeSynth.after_first_chunk()


class FakePlayer:
    level = 0.25

    def __init__(self) -> None:
        self.items: list[tuple[np.ndarray, int]] = []
        self.begins = 0
        self.ended = threading.Event()
        self.stops = 0

    def begin(self) -> None:
        self.begins += 1
        self.ended.clear()

    def enqueue(self, samples: np.ndarray, sample_rate: int) -> None:
        self.items.append((samples, sample_rate))

    def end(self) -> None:
        self.ended.set()

    def drain(self) -> None:
        self.ended.wait(2)

    def stop(self) -> None:
        self.stops += 1
        self.ended.set()


@pytest.fixture(autouse=True)
def reset_synth() -> None:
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
    root.mkdir(parents=True, exist_ok=True)
    (root / "voices.bin").write_bytes(b"v")
    for name in ("model.onnx", "model.int8.onnx", "tokens.txt"):
        (root / name).write_bytes(b"x")


# ---------------------------------------------------------------- speak


def test_speak_streams_every_chunk_to_the_player() -> None:
    synth = FakeSynth(Config())
    player = FakePlayer()
    wrapper = SherpaTTS(synth, player=player, sid=3, speed=1.2)

    wrapper.speak("  Hello there  ")

    assert synth.calls == [("Hello there", 3, 1.2)]
    assert [rate for _, rate in player.items] == [24_000, 24_000]
    assert [samples.size for samples, _ in player.items] == [100, 200]
    assert player.begins == 1
    assert wrapper.level == 0.25


def test_chunks_are_copied_because_sherpa_reuses_its_memory(monkeypatch) -> None:
    memory = np.ones(100, dtype=np.float32)
    monkeypatch.setattr(FakeSynth, "chunks", (memory,))
    FakeSynth.after_first_chunk = lambda: memory.fill(0)
    player = FakePlayer()

    SherpaTTS(FakeSynth(Config()), player=player).speak("Hello")

    assert player.items[0][0].min() == 1


def test_stop_during_synthesis_keeps_earlier_chunks_only() -> None:
    synth = FakeSynth(Config())
    player = FakePlayer()
    wrapper = SherpaTTS(synth, player=player)
    FakeSynth.after_first_chunk = wrapper.stop

    wrapper.speak("A long sentence")

    assert [samples.size for samples, _ in player.items] == [100]
    assert player.stops == 1

    FakeSynth.after_first_chunk = None
    wrapper.speak("And again")
    assert [samples.size for samples, _ in player.items] == [100, 100, 200]


def test_stop_returns_at_once_although_the_model_still_works() -> None:
    working, release = threading.Event(), threading.Event()

    def slow() -> None:
        working.set()
        release.wait(5)

    FakeSynth.after_first_chunk = slow
    synth = FakeSynth(Config())
    wrapper = SherpaTTS(synth, player=FakePlayer())
    speaking = threading.Thread(target=wrapper.speak, args=("A long sentence",))
    speaking.start()
    assert working.wait(2)

    wrapper.stop()
    speaking.join(1)
    assert not speaking.is_alive()

    FakeSynth.after_first_chunk = None
    following = threading.Thread(target=wrapper.speak, args=("The next one",))
    following.start()
    following.join(0.05)
    assert len(synth.calls) == 1  # one sentence at a time on one model
    release.set()
    following.join(2)
    assert len(synth.calls) == 2


def test_empty_text_does_nothing() -> None:
    synth = FakeSynth(Config())
    player = FakePlayer()

    SherpaTTS(synth, player=player).speak("   ")

    assert synth.calls == []
    assert player.items == []


def test_a_reply_is_spoken_while_it_is_still_being_written() -> None:
    written: queue.SimpleQueue[str | None] = queue.SimpleQueue()
    synth = FakeSynth(Config())
    player = FakePlayer()
    wrapper = SherpaTTS(synth, player=player)
    speaking = threading.Thread(target=wrapper.speak, args=(iter(written.get, None),))
    speaking.start()
    written.put("The first sentence.")
    deadline = time.monotonic() + 2
    while not synth.calls and time.monotonic() < deadline:
        time.sleep(0.005)
    assert [text for text, _, _ in synth.calls] == ["The first sentence."]
    assert speaking.is_alive()

    written.put("The second one.")
    written.put(None)
    speaking.join(2)
    assert not speaking.is_alive()
    assert [text for text, _, _ in synth.calls] == ["The first sentence.", "The second one."]
    assert player.begins == 1  # one sound without a gap


def test_stop_ends_a_reply_that_waits_for_its_next_sentence() -> None:
    written: queue.SimpleQueue[str | None] = queue.SimpleQueue()
    wrapper = SherpaTTS(FakeSynth(Config()), player=FakePlayer())
    speaking = threading.Thread(target=wrapper.speak, args=(iter(written.get, None),))
    speaking.start()
    time.sleep(0.02)
    wrapper.stop()
    speaking.join(1)
    assert not speaking.is_alive()
    written.put(None)


def test_synthesis_errors_reach_the_caller() -> None:
    FakeSynth.error = RuntimeError("onnx failed")
    wrapper = SherpaTTS(FakeSynth(Config()), player=FakePlayer())

    with pytest.raises(TTSError, match="onnx failed"):
        wrapper.speak("hello")


def test_sample_rate_comes_from_the_synthesizer() -> None:
    assert SherpaTTS(FakeSynth(Config()), player=FakePlayer()).sample_rate == 24_000


# ---------------------------------------------------------------- builders


def test_kokoro_config_uses_the_int8_model_and_the_lexicon(fake_sherpa, tmp_path) -> None:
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
    }
    assert synth.config.kwargs["rule_fsts"] == str(tn)


def test_vits_config(fake_sherpa, tmp_path) -> None:
    for name in ("en_US-amy-low.onnx", "tokens.txt"):
        (tmp_path / name).write_bytes(b"x")

    synth = build_tts(info("vits"), tmp_path, lexicon=tmp_path / "missing.txt")

    assert synth.config.kwargs["model"].kwargs["vits"].kwargs == {
        "model": str(tmp_path / "en_US-amy-low.onnx"),
        "tokens": str(tmp_path / "tokens.txt"),
        "lexicon": "",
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
