from types import SimpleNamespace

import numpy as np
import pytest

from localdive.voice import vad as vad_module
from localdive.voice.vad import WINDOW_SIZE, SileroVad, VadError


class FakeDetector:
    configs: list[tuple[dict, float]] = []
    fail_with: Exception | None = None

    def __init__(self, config: dict, buffer_size_in_seconds: float = 60.0) -> None:
        if FakeDetector.fail_with is not None:
            raise FakeDetector.fail_with
        FakeDetector.configs.append((config, buffer_size_in_seconds))
        self.config = config
        self.windows: list[int] = []
        self.queue: list[SimpleNamespace] = []
        self.flushed = False
        self.resets = 0
        self.speech = False

    def accept_waveform(self, samples: np.ndarray) -> None:
        self.windows.append(int(samples.size))

    def empty(self) -> bool:
        return not self.queue

    @property
    def front(self) -> SimpleNamespace:
        return self.queue[0]

    def pop(self) -> None:
        self.queue.pop(0)

    def is_speech_detected(self) -> bool:
        return self.speech

    def flush(self) -> None:
        self.flushed = True

    def reset(self) -> None:
        self.resets += 1


@pytest.fixture(autouse=True)
def fake_sherpa(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeDetector.configs = []
    FakeDetector.fail_with = None
    fake = SimpleNamespace(
        VadModelConfig=lambda **kwargs: kwargs,
        SileroVadModelConfig=lambda **kwargs: kwargs,
        VoiceActivityDetector=FakeDetector,
    )
    monkeypatch.setattr(vad_module, "sherpa_onnx", fake)


def make_vad(**kwargs: float) -> tuple[SileroVad, FakeDetector]:
    vad = SileroVad("/models/silero_vad.onnx", **kwargs)
    return vad, vad._vad


def test_config_is_passed_through() -> None:
    vad, instance = make_vad(threshold=0.6, min_silence=0.3, buffer_seconds=12.0)

    config, buffer = FakeDetector.configs[0]
    assert config["silero_vad"] == {
        "model": "/models/silero_vad.onnx",
        "threshold": 0.6,
        "min_silence_duration": 0.3,
        "min_speech_duration": 0.25,
        "max_speech_duration": 15.0,
        "window_size": WINDOW_SIZE,
    }
    assert (config["sample_rate"], config["num_threads"], config["provider"], config["debug"]) == (
        16_000,
        1,
        "cpu",
        False,
    )
    assert buffer == 12.0
    assert instance.windows == []


def test_loader_failure_becomes_a_vad_error() -> None:
    FakeDetector.fail_with = RuntimeError("bad model")

    with pytest.raises(VadError, match="bad model"):
        SileroVad("/models/silero_vad.onnx")


def test_feed_only_passes_whole_windows() -> None:
    vad, instance = make_vad()

    assert vad.feed(np.zeros(1_200, dtype=np.float32)) == []
    assert instance.windows == [WINDOW_SIZE, WINDOW_SIZE]

    vad.feed(np.zeros(100, dtype=np.float32))
    assert instance.windows == [WINDOW_SIZE, WINDOW_SIZE]
    vad.feed(np.zeros(324, dtype=np.float32))
    assert instance.windows == [WINDOW_SIZE, WINDOW_SIZE, WINDOW_SIZE]


def test_finished_utterances_are_returned_as_copies() -> None:
    vad, instance = make_vad()
    samples = np.arange(1_000, dtype=np.float32)
    instance.queue.append(SimpleNamespace(start=0, samples=samples))

    segments = vad.feed(np.zeros(WINDOW_SIZE, dtype=np.float32))

    assert len(segments) == 1
    assert segments[0].dtype == np.float32
    assert segments[0].tolist() == samples.tolist()
    assert segments[0] is not samples
    assert instance.empty()


def test_speech_flag_and_reset() -> None:
    vad, instance = make_vad()

    assert vad.speech_detected is False
    instance.speech = True
    assert vad.speech_detected is True

    vad.feed(np.zeros(300, dtype=np.float32))
    vad.reset()
    assert instance.resets == 1
    vad.feed(np.zeros(300, dtype=np.float32))
    assert instance.windows == []


def test_flush_returns_trailing_speech() -> None:
    vad, instance = make_vad()
    assert vad.flush() is None
    assert instance.flushed is True

    instance.queue.append(SimpleNamespace(start=0, samples=np.ones(10, dtype=np.float32)))
    assert vad.flush() is not None


def test_empty_input_is_ignored() -> None:
    vad, instance = make_vad()

    assert vad.feed(np.zeros(0, dtype=np.float32)) == []
    assert instance.windows == []
