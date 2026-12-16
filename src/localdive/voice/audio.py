"""Microphone and speaker through sounddevice (PortAudio).

sounddevice opens PortAudio when it is imported, which fails without an audio server (headless
machines, CI, SSH). It is imported when audio is needed, so importing localdive never touches
the audio hardware. Every failure is an AudioError that says what went wrong.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from types import ModuleType

import numpy as np

SAMPLE_RATE = 16_000
BLOCK = 512
_IDLE_SECONDS = 1.0
_DEAD_SECONDS = 3.0
_POLL = 0.2

_devices = threading.RLock()
"""Held while a device opens or the list of devices is read again."""
_outputs: set[AudioPlayer] = set()
"""Players with an open output stream."""


class AudioError(RuntimeError):
    """Audio I/O is unavailable on this machine."""


def _portaudio() -> ModuleType:
    try:
        import sounddevice
    except ImportError as exc:
        raise AudioError(
            "audio is unavailable: sounddevice is not installed. "
            "Install localdive[voice] from source: "
            "https://github.com/EschatiaLabs/localdive#install"
        ) from exc
    except Exception as exc:  # no PortAudio library or no audio server
        raise AudioError(f"audio is unavailable: {exc}") from exc
    return sounddevice


@dataclass(frozen=True)
class Device:
    index: int
    name: str
    inputs: int
    outputs: int
    sample_rate: float


def refresh_devices() -> None:
    """See devices that were plugged in since the start. PortAudio lists them only once.

    Nothing happens while a reply plays, because this would cut it off.
    """
    with _devices:
        if any(player._stream.active for player in _outputs):
            return
        for player in list(_outputs):
            player._close_stream()
        pa = _portaudio()
        pa._terminate()
        pa._initialize()


def list_devices() -> list[Device]:
    """Every input and output PortAudio can see."""
    pa = _portaudio()
    try:
        devices = pa.query_devices()
    except Exception as exc:
        raise AudioError(f"audio is unavailable: {exc}") from exc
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


def measure_latency(device: int | None = None) -> float:
    """Round-trip milliseconds of a short capture, for ``localdive doctor --voice``."""
    pa = _portaudio()
    started = time.monotonic()
    try:
        pa.rec(800, samplerate=SAMPLE_RATE, channels=1, dtype="float32", device=device)
        pa.wait()
    except Exception as exc:
        raise AudioError(f"audio is unavailable: {exc}") from exc
    return (time.monotonic() - started) * 1000.0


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


class Microphone:
    """Hands mono float32 blocks at 16 kHz to ``on_block`` while it is open.

    ``on_block`` runs on the audio thread and must return at once.
    """

    def __init__(
        self, on_block: Callable[[np.ndarray], None], device: int | str | None = None
    ) -> None:
        self.on_block = on_block
        self.device = device
        self._stream: object | None = None

    def open(self) -> None:
        with _devices:
            if self._stream is not None:
                return
            try:
                self._stream = _portaudio().InputStream(
                    samplerate=SAMPLE_RATE,
                    channels=1,
                    dtype="float32",
                    blocksize=BLOCK,
                    device=self.device,
                    callback=self._on_data,
                )
                self._stream.start()
            except Exception as exc:
                self.close()
                raise AudioError(str(exc)) from exc

    def close(self) -> None:
        with _devices:
            stream, self._stream = self._stream, None
            if stream is not None:
                stream.close()

    def _on_data(self, indata: np.ndarray, frames: int, time_info: object, status: object) -> None:
        self.on_block(np.array(indata[:, 0], dtype=np.float32))


class AudioPlayer:
    """Plays chunks in order and without gaps on an output device.

    ``stop()`` is heard within one audio block. ``level`` is the loudness of the block that
    plays now, the session compares it with what the microphone hears.
    """

    def __init__(self, device: int | str | None = None) -> None:
        self.device = device
        self.level = 0.0
        self._chunks: deque[np.ndarray] = deque()
        self._lock = threading.Lock()
        self._ended = False
        self._played = threading.Event()
        self._stopped = threading.Event()
        self._stream: object | None = None
        self._rate = 0
        self._idle = 0
        self._beat = 0.0

    def begin(self) -> None:
        """Prepare a new utterance."""
        with self._lock:
            self._chunks.clear()
            self._ended = False
        self._played.clear()
        self._stopped.clear()

    def enqueue(self, samples: np.ndarray, sample_rate: int) -> None:
        if self._stopped.is_set():
            return
        with self._lock:
            self._chunks.append(np.asarray(samples, dtype=np.float32).reshape(-1))
        self._open(int(sample_rate))

    def end(self) -> None:
        """No more chunks follow, so drain() returns once everything has played."""
        with self._lock:
            self._ended = True
            if not self._chunks:
                self._played.set()

    def stop(self) -> None:
        """Interrupt playback. Safe from any thread."""
        self._stopped.set()
        with self._lock:
            self._chunks.clear()
        self._played.set()

    def drain(self) -> None:
        """Block until the user has heard everything or stop() was called."""
        while not self._played.wait(_POLL):
            if self._chunks and time.monotonic() - self._beat > _DEAD_SECONDS:
                self.close()
                raise AudioError("the speaker does not take any sound")
        # The device still holds what was handed over last.
        self._stopped.wait(getattr(self._stream, "latency", 0.0))
        self.level = 0.0

    def close(self) -> None:
        self.stop()
        self._close_stream()

    def _close_stream(self) -> None:
        with _devices:
            stream, self._stream = self._stream, None
            if stream is not None:
                _outputs.discard(self)
                stream.close()

    def _open(self, sample_rate: int) -> None:
        with _devices:
            if self._stream is not None and self._stream.active and sample_rate == self._rate:
                return
            self._close_stream()
            self._rate, self._idle, self._beat = sample_rate, 0, time.monotonic()
            try:
                self._stream = _portaudio().OutputStream(
                    samplerate=sample_rate,
                    channels=1,
                    dtype="float32",
                    device=self.device,
                    callback=self._fill,
                )
                _outputs.add(self)
                self._stream.start()
            except Exception as exc:
                self.close()
                raise AudioError(str(exc)) from exc

    def _fill(self, outdata: np.ndarray, frames: int, time_info: object, status: object) -> None:
        self._beat = time.monotonic()
        outdata.fill(0)
        filled = 0
        with self._lock:
            while filled < frames and self._chunks:
                chunk = self._chunks[0]
                part = chunk[: frames - filled]
                outdata[filled : filled + part.size, 0] = part
                filled += part.size
                if part.size == chunk.size:
                    self._chunks.popleft()
                else:
                    self._chunks[0] = chunk[part.size :]
            if self._ended and not self._chunks:
                self._played.set()
        self.level = float(np.sqrt(np.mean(np.square(outdata)))) if filled else 0.0
        self._idle = 0 if filled else self._idle + frames
        if self._idle > _IDLE_SECONDS * self._rate:
            # An open output keeps laptops awake and headsets busy.
            raise _portaudio().CallbackStop
