from types import SimpleNamespace

import numpy as np
import pytest

from localdive.voice import stt
from localdive.voice.models import ModelInfo
from localdive.voice.stt import SherpaSTT, STTError, build_recognizer


class FakeStream:
    def __init__(self, text: str = "  hello there  ") -> None:
        self.accepted: tuple[int, np.ndarray] | None = None
        self.decoded = False
        self.result = SimpleNamespace(text=text)

    def accept_waveform(self, sample_rate: int, samples: np.ndarray) -> None:
        self.accepted = (sample_rate, samples)


class FakeRecognizer:
    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs
        self.streams: list[FakeStream] = []

    def create_stream(self) -> FakeStream:
        stream = FakeStream()
        self.streams.append(stream)
        return stream

    def decode_stream(self, stream: FakeStream) -> None:
        stream.decoded = True


class FakeOfflineRecognizer:
    calls: dict[str, dict] = {}
    fail_with: Exception | None = None

    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs

    @classmethod
    def _record(cls, name: str, kwargs: dict) -> "FakeOfflineRecognizer":
        if cls.fail_with is not None:
            raise cls.fail_with
        cls.calls[name] = kwargs
        return FakeOfflineRecognizer(**kwargs)

    @classmethod
    def from_moonshine_v2(cls, **kwargs: object) -> "FakeOfflineRecognizer":
        return cls._record("moonshine_v2", kwargs)

    @classmethod
    def from_moonshine(cls, **kwargs: object) -> "FakeOfflineRecognizer":
        return cls._record("moonshine", kwargs)

    @classmethod
    def from_sense_voice(cls, **kwargs: object) -> "FakeOfflineRecognizer":
        return cls._record("sense_voice", kwargs)


@pytest.fixture
def fake_sherpa(monkeypatch: pytest.MonkeyPatch) -> type[FakeOfflineRecognizer]:
    FakeOfflineRecognizer.calls = {}
    FakeOfflineRecognizer.fail_with = None
    monkeypatch.setattr(
        stt, "sherpa_onnx", SimpleNamespace(OfflineRecognizer=FakeOfflineRecognizer)
    )
    return FakeOfflineRecognizer


def info(engine: str) -> ModelInfo:
    return ModelInfo(
        key="m",
        kind="stt",
        name="m",
        url="https://x/m.tar.bz2",
        size=1,
        sha256=None,
        license="MIT",
        engine=engine,
    )


def write(root, names: list[str]) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for name in names:
        (root / name).write_bytes(b"x")


def test_moonshine_v2_layout(fake_sherpa: type[FakeOfflineRecognizer], tmp_path) -> None:
    write(tmp_path, ["encoder_model.ort", "decoder_model_merged.ort", "tokens.txt"])

    build_recognizer(info("moonshine_v2"), tmp_path, num_threads=2)

    assert fake_sherpa.calls["moonshine_v2"] == {
        "encoder": str(tmp_path / "encoder_model.ort"),
        "decoder": str(tmp_path / "decoder_model_merged.ort"),
        "tokens": str(tmp_path / "tokens.txt"),
        "num_threads": 2,
    }


def test_moonshine_v2_needs_a_new_sherpa(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    write(tmp_path, ["encoder_model.ort", "decoder_model_merged.ort", "tokens.txt"])
    monkeypatch.setattr(stt, "sherpa_onnx", SimpleNamespace(OfflineRecognizer=SimpleNamespace()))

    with pytest.raises(STTError, match="sherpa-onnx 1.13"):
        build_recognizer(info("moonshine_v2"), tmp_path)


def test_moonshine_v1_layout(fake_sherpa: type[FakeOfflineRecognizer], tmp_path) -> None:
    write(
        tmp_path,
        [
            "preprocess.onnx",
            "encode.int8.onnx",
            "uncached_decode.int8.onnx",
            "cached_decode.int8.onnx",
            "tokens.txt",
        ],
    )

    build_recognizer(info("moonshine"), tmp_path)

    assert fake_sherpa.calls["moonshine"]["preprocessor"] == str(tmp_path / "preprocess.onnx")
    assert fake_sherpa.calls["moonshine"]["encoder"] == str(tmp_path / "encode.int8.onnx")
    assert fake_sherpa.calls["moonshine"]["uncached_decoder"] == str(
        tmp_path / "uncached_decode.int8.onnx"
    )
    assert fake_sherpa.calls["moonshine"]["cached_decoder"] == str(
        tmp_path / "cached_decode.int8.onnx"
    )


def test_sense_voice_prefers_int8_and_auto_language(
    fake_sherpa: type[FakeOfflineRecognizer], tmp_path
) -> None:
    write(tmp_path, ["model.onnx", "model.int8.onnx", "tokens.txt"])

    build_recognizer(info("sense_voice"), tmp_path)

    call = fake_sherpa.calls["sense_voice"]
    assert call["model"] == str(tmp_path / "model.int8.onnx")
    assert call["tokens"] == str(tmp_path / "tokens.txt")
    assert call["language"] == "auto"
    assert call["use_itn"] is True


def test_unknown_engine_is_rejected(fake_sherpa: type[FakeOfflineRecognizer], tmp_path) -> None:
    with pytest.raises(STTError, match="unknown STT engine"):
        build_recognizer(info("whisper"), tmp_path)


def test_missing_model_file_is_reported(fake_sherpa: type[FakeOfflineRecognizer], tmp_path) -> None:
    write(tmp_path, ["tokens.txt"])

    with pytest.raises(STTError, match="no file matches encoder_model"):
        build_recognizer(info("moonshine_v2"), tmp_path)


def test_loader_failures_become_stt_errors(
    fake_sherpa: type[FakeOfflineRecognizer], tmp_path
) -> None:
    write(tmp_path, ["encoder_model.ort", "decoder_model_merged.ort", "tokens.txt"])
    fake_sherpa.fail_with = RuntimeError("bad onnx")

    with pytest.raises(RuntimeError, match="bad onnx"):
        build_recognizer(info("moonshine_v2"), tmp_path)


def test_transcribe_feeds_audio_and_returns_stripped_text() -> None:
    recognizer = FakeRecognizer()
    wrapper = SherpaSTT(recognizer)

    text = wrapper.transcribe(np.zeros(16_000, dtype=np.float32), 16_000)

    assert text == "hello there"
    stream = recognizer.streams[0]
    assert stream.decoded is True
    assert stream.accepted[0] == 16_000
    assert stream.accepted[1].dtype == np.float32
    assert stream.accepted[1].shape == (16_000,)


def test_transcribe_uses_the_sample_rate_it_is_given() -> None:
    recognizer = FakeRecognizer()

    SherpaSTT(recognizer).transcribe(np.zeros(8_000, dtype=np.float64), 8_000)

    assert recognizer.streams[0].accepted[0] == 8_000
    assert recognizer.streams[0].accepted[1].dtype == np.float32


def test_transcribe_flattens_multichannel_audio() -> None:
    recognizer = FakeRecognizer()

    SherpaSTT(recognizer).transcribe(np.zeros((100, 2)), 16_000)

    assert recognizer.streams[0].accepted[1].shape == (200,)


def test_empty_audio_skips_the_recognizer() -> None:
    recognizer = FakeRecognizer()

    assert SherpaSTT(recognizer).transcribe(np.zeros(0), 16_000) == ""
    assert recognizer.streams == []


def test_decode_errors_become_stt_errors() -> None:
    recognizer = FakeRecognizer()

    def broken(stream: FakeStream) -> None:
        raise RuntimeError("boom")

    recognizer.decode_stream = broken  # type: ignore[method-assign]
    with pytest.raises(STTError, match="boom"):
        SherpaSTT(recognizer).transcribe(np.zeros(16_000, dtype=np.float32), 16_000)
