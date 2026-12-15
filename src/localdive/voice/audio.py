"""Microphone capture and playback through sounddevice (PortAudio).

sounddevice raises OSError at import time when the PortAudio library is missing, so the import
is guarded and every entry point reports a plain AudioError instead.
"""

from __future__ import annotations

import queue
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from types import ModuleType

import numpy as np

try:
    import sounddevice as sd
except (ImportError, OSError) as exc:  # PortAudio missing, or the voice extra is not installed
    sd = None
    _SD_ERROR: Exception | None = exc
else:
    _SD_ERROR = None

SAMPLE_RATE = 16_000
BLOCK = 512
_POLL = 0.02


class AudioError(RuntimeError):
    """Audio I/O is unavailable on this machine."""


def _portaudio() -> ModuleType:
    if sd is None:
        raise AudioError(
            f"audio is unavailable ({_SD_ERROR}). Install the voice extra "
            "(pip install localdive[voice]) and make sure PortAudio is present"
        )
    return sd


@dataclass(frozen=True)
class Device:
    index: int
    name: str
    inputs: int
    outputs: int
    sample_rate: float


def list_devices() -> list[Device]:
    """Every input and output PortAudio can see."""
    devices = _portaudio().query_devices()
    return [
        Device(
            index=index,
            name=str(info["name"]),
            inputs=int(info["max_input_channels"]),
            outputs=int(info["max_output_channels"]),
            sample_rate=float(info["default_samplerate"]),
        )
        for index, info in enumerate(devices)
    ]


class Recorder:
    """Mono capture at a fixed sample rate.

    The stream stays open between takes so a take starts without device latency. Audio is only
    kept while a take is active. ``on_chunk`` sees every block while the stream is open, which
    is what the hands-free VAD needs.
    """

    def __init__(
        self,
        device: int | None = None,
        *,
        sample_rate: int = SAMPLE_RATE,
        block: int = BLOCK,
        max_seconds: float = 30.0,
    ) -> None:
        self.device = device
        self.sample_rate = sample_rate
        self.block = block
        self.max_seconds = max_seconds
        self.on_chunk: Callable[[np.ndarray], None] | None = None
        self._stream: object | None = None
        self._chunks: list[np.ndarray] = []
        self._count = 0
        self._limit = int(max_seconds * sample_rate)
        self._active = False
        self._lock = threading.Lock()

    @property
    def active(self) -> bool:
        return self._active

    def open(self) -> None:
        if self._stream is not None:
            return
        self._stream = _portaudio().InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="float32",
            blocksize=self.block,
            device=self.device,
            callback=self._on_data,
        )
        self._stream.start()

    def close(self) -> None:
        stream, self._stream = self._stream, None
        if stream is not None:
            stream.stop()
            stream.close()
        with self._lock:
            self._active = False
            self._chunks = []
            self._count = 0

    def start(self, max_seconds: float | None = None) -> None:
        """Start a new take. Audio captured before this call is discarded."""
        self.open()
        with self._lock:
            self._chunks = []
            self._count = 0
            self._limit = int((max_seconds or self.max_seconds) * self.sample_rate)
            self._active = True

    def stop(self) -> tuple[np.ndarray, int]:
        """End the take and return its samples as float32 in [-1, 1]."""
        with self._lock:
            self._active = False
            chunks, self._chunks = self._chunks, []
        samples = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)
        return samples, self.sample_rate

    def _on_data(self, indata: np.ndarray, frames: int, time_info: object, status: object) -> None:
        block = np.asarray(indata, dtype=np.float32)[:, 0]
        if self.on_chunk is not None:
            self.on_chunk(block)
        if not self._active:
            return
        with self._lock:
            if not self._active or self._count >= self._limit:
                return
            self._chunks.append(block.copy())
            self._count += block.size


class AudioPlayer:
    """Plays chunks in order on an output device.

    ``stop()`` cuts the chunk that is playing within one poll interval, so speech can be
    interrupted mid-sentence.
    """

    def __init__(self, device: int | None = None) -> None:
        self.device = device
        self._queue: queue.Queue[tuple[np.ndarray, int] | None] = queue.Queue()
        self._stopped = threading.Event()

    @property
    def stopped(self) -> bool:
        return self._stopped.is_set()

    def begin(self) -> None:
        """Prepare a new utterance: drop stale chunks and clear the stop flag."""
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        self._stopped.clear()

    def enqueue(self, samples: np.ndarray, sample_rate: int) -> None:
        self._queue.put((np.asarray(samples, dtype=np.float32), int(sample_rate)))

    def end(self) -> None:
        """Mark the end of the utterance so drain() returns once everything has played."""
        self._queue.put(None)

    def stop(self) -> None:
        """Interrupt playback. Safe from any thread."""
        self._stopped.set()

    def drain(self, should_stop: Callable[[], bool] | None = None) -> None:
        """Play until end() or stop(). Blocks the calling thread."""
        pa = _portaudio()
        while not self._stopped.is_set():
            try:
                item = self._queue.get(timeout=_POLL)
            except queue.Empty:
                if should_stop is not None and should_stop():
                    return
                continue
            if item is None:
                return
            samples, rate = item
            if samples.size == 0:
                continue
            pa.play(samples, samplerate=rate, device=self.device)
            stream = pa.get_stream()
            while stream is not None and stream.active:
                if self._stopped.is_set():
                    pa.stop()
                    break
                time.sleep(_POLL)
            if self._stopped.is_set() or (should_stop is not None and should_stop()):
                return
