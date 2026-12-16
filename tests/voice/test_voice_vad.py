from types import SimpleNamespace

import numpy as np
import pytest

from localdive.voice import vad as vad_module
from localdive.voice.vad import SpeechDetector, VadError


class FakeVadModel:
    error: Exception | None = None

    def __init__(self, config: dict) -> None:
        self.config = config
        self.resets = 0

    @classmethod
    def create(cls, config: dict) -> "FakeVadModel":
        if cls.error is not None:
            raise cls.error
        return cls(config)

    def is_speech(self, block: np.ndarray) -> int:
        return int(block.max() > 0.5)

    def reset(self) -> None:
        self.resets += 1


@pytest.fixture(autouse=True)
def fake_sherpa(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(FakeVadModel, "error", None)
    fake = SimpleNamespace(
        VadModelConfig=lambda **kwargs: kwargs,
        SileroVadModelConfig=lambda **kwargs: kwargs,
        VadModel=FakeVadModel,
    )
    monkeypatch.setattr(vad_module, "sherpa_onnx", fake)


def test_each_block_is_speech_or_not() -> None:
    detector = SpeechDetector("/models/silero_vad.onnx", threshold=0.6)
    assert detector.is_speech(np.ones(512, dtype=np.float32)) is True
    assert detector.is_speech(np.zeros(512, dtype=np.float32)) is False
    detector.reset()
    model = detector._vad
    assert model.resets == 1
    assert model.config["sample_rate"] == 16_000
    assert model.config["silero_vad"]["model"] == "/models/silero_vad.onnx"
    assert model.config["silero_vad"]["threshold"] == 0.6


def test_a_broken_model_says_which_file(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(FakeVadModel, "error", RuntimeError("bad model"))
    with pytest.raises(VadError, match="silero_vad.onnx: bad model"):
        SpeechDetector("/models/silero_vad.onnx")
