import threading
from collections.abc import Callable

import numpy as np
import pytest


class FakeSTT:
    def __init__(self, text: str = "open settings") -> None:
        self.text = text
        self.calls: list[tuple[int, int]] = []
        self.error: Exception | None = None

    def transcribe(self, audio: np.ndarray, sample_rate: int) -> str:
        self.calls.append((int(audio.size), sample_rate))
        if self.error is not None:
            raise self.error
        return self.text


class FakeRecorder:
    """Same surface as localdive.voice.audio.Recorder, without PortAudio."""

    def __init__(self) -> None:
        self.opened = False
        self.starts = 0
        self.on_chunk: Callable[[np.ndarray], None] | None = None
        self._active = False
        self._chunks: list[np.ndarray] = []

    def open(self) -> None:
        self.opened = True

    def close(self) -> None:
        self.opened = False
        self._active = False

    def start(self, max_seconds: float | None = None) -> None:
        self.starts += 1
        self._active = True
        self._chunks = []

    def stop(self) -> tuple[np.ndarray, int]:
        self._active = False
        chunks, self._chunks = self._chunks, []
        samples = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)
        return samples, 16_000

    def push(self, block: np.ndarray) -> None:
        if self._active:
            self._chunks.append(block)


class FakeTTS:
    """speak() blocks until the sentence is released or stopped."""

    def __init__(self) -> None:
        self.sample_rate = 24_000
        self.texts: list[str] = []
        self.stops = 0
        self._done = threading.Event()
        self._lock = threading.Lock()

    def speak(self, text: str) -> None:
        with self._lock:
            self.texts.append(text)
            done = self._done = threading.Event()
        done.wait(5)

    def stop(self) -> None:
        self.stops += 1
        self._done.set()

    def finish(self) -> None:
        self._done.set()


@pytest.fixture
def fake_stt() -> FakeSTT:
    return FakeSTT()


@pytest.fixture
def fake_recorder() -> FakeRecorder:
    return FakeRecorder()


@pytest.fixture
def fake_tts() -> FakeTTS:
    return FakeTTS()
