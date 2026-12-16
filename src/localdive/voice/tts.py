"""Offline speech synthesis through sherpa-onnx."""

from __future__ import annotations

import threading
from collections.abc import Iterable
from pathlib import Path

import httpx
import numpy as np
import sherpa_onnx

from localdive.voice.audio import AudioPlayer
from localdive.voice.models import DEFAULT_TTS, ModelInfo, Progress, ensure_models, get

KOKORO_V0_19_VOICES = (
    "af",
    "af_bella",
    "af_nicole",
    "af_sarah",
    "af_sky",
    "am_adam",
    "am_michael",
    "bf_emma",
    "bf_isabella",
    "bm_george",
    "bm_lewis",
)
"""Speaker ids of the Kokoro v0.19 voices.bin file, in file order."""

_STOP, _CONTINUE = 0, 1
"""What the generate() callback of sherpa-onnx 2.x returns."""


class TTSError(RuntimeError):
    """A synthesizer could not be built or speaking failed."""


def _pick(model_dir: Path, pattern: str) -> Path:
    matches = sorted(p for p in model_dir.glob(pattern) if p.is_file())
    if not matches:
        raise TTSError(f"{model_dir}: no file matches {pattern}")
    quantized = [p for p in matches if ".int8." in p.name]
    return (quantized or matches)[0]


def _or_empty(path: Path | None) -> str:
    return str(path) if path is not None and path.exists() else ""


def voice_sid(model_dir: Path, engine: str, voice: str | None, default: int) -> int:
    """Translate a voice name into the speaker id sherpa-onnx expects."""
    if voice is None:
        return default
    if engine == "kokoro" and voice in KOKORO_V0_19_VOICES:
        return KOKORO_V0_19_VOICES.index(voice)
    names = sorted(p.stem for p in (model_dir / "voices").glob("*.bin"))
    if voice in names:
        return names.index(voice)
    raise TTSError(f"unknown voice {voice!r} for the {engine} model")


def build_tts(
    info: ModelInfo,
    model_dir: Path,
    *,
    lexicon: Path | None = None,
    text_normalisation: Path | None = None,
    num_threads: int = 1,
) -> object:
    """Create the sherpa-onnx synthesizer for a registry entry."""
    tokens = _pick(model_dir, "tokens.txt")
    if info.engine == "kokoro":
        voices = model_dir / "voices.bin"
        if not voices.is_file():
            voices = model_dir / "voices"
        model_config = sherpa_onnx.OfflineTtsModelConfig(
            kokoro=sherpa_onnx.OfflineTtsKokoroModelConfig(
                model=str(_pick(model_dir, "model*.onnx")),
                voices=str(voices),
                tokens=str(tokens),
                lexicon=_or_empty(lexicon),
            ),
            num_threads=num_threads,
            provider="cpu",
            debug=False,
        )
    elif info.engine == "vits":
        model_config = sherpa_onnx.OfflineTtsModelConfig(
            vits=sherpa_onnx.OfflineTtsVitsModelConfig(
                model=str(_pick(model_dir, "*.onnx")),
                tokens=str(tokens),
                lexicon=_or_empty(lexicon),
            ),
            num_threads=num_threads,
            provider="cpu",
            debug=False,
        )
    else:
        raise TTSError(f"{info.key}: unknown TTS engine {info.engine!r}")

    config = sherpa_onnx.OfflineTtsConfig(
        model=model_config,
        rule_fsts=_or_empty(text_normalisation),
    )
    if not config.validate():
        raise TTSError(f"{info.key}: sherpa-onnx rejected the TTS configuration")
    try:
        return sherpa_onnx.OfflineTts(config)
    except Exception as exc:
        raise TTSError(f"cannot load the TTS model {info.key}: {exc}") from exc


class Speaker:
    """Implements the TTS protocol on top of a player. A subclass turns one sentence into audio.

    Synthesis runs on a worker thread, so a sentence starts to play before it is finished and the
    next one is prepared meanwhile. ``stop`` silences the voice at once, the rest of the synthesis
    ends in the background.
    """

    def __init__(self, player: AudioPlayer) -> None:
        self._player = player
        self._stop = threading.Event()
        self._worker: threading.Thread | None = None
        self._error: BaseException | None = None

    def _synthesize(self, sentence: str) -> None:
        """Hand the audio of one sentence to the player. Return early once _stop is set."""
        raise NotImplementedError

    @property
    def level(self) -> float:
        """How loud the voice is right now."""
        return self._player.level

    def speak(self, text: str | Iterable[str]) -> None:
        """Block until everything has played or stop() was called.

        An iterator of sentences can be given while they are still being written.
        """
        sentences = [text] if isinstance(text, str) else text
        if self._worker is not None:
            self._worker.join()
        self._stop.clear()
        self._error = None
        self._player.begin()
        self._worker = threading.Thread(
            target=self._work, args=(sentences,), name="localdive-tts", daemon=True
        )
        self._worker.start()
        self._player.drain()
        if self._error is not None:
            raise TTSError(f"speech synthesis failed: {self._error}") from self._error

    def _work(self, sentences: Iterable[str]) -> None:
        try:
            for sentence in sentences:
                if self._stop.is_set():
                    break
                if sentence.strip():
                    self._synthesize(sentence.strip())
        except Exception as exc:
            # speak() raises it on the caller's thread.
            self._error = exc
        finally:
            self._player.end()

    def stop(self) -> None:
        """Silence the voice. Safe from any thread."""
        self._stop.set()
        self._player.stop()


class SherpaTTS(Speaker):
    """Speaks with a sherpa-onnx model."""

    def __init__(
        self, tts: object, *, player: AudioPlayer, sid: int = 0, speed: float = 1.0
    ) -> None:
        super().__init__(player)
        self._tts = tts
        self.sid = sid
        self.speed = speed

    @property
    def sample_rate(self) -> int:
        return int(self._tts.sample_rate)  # type: ignore[attr-defined]

    def _synthesize(self, sentence: str) -> None:
        self._tts.generate(  # type: ignore[attr-defined]
            sentence, sid=self.sid, speed=self.speed, callback=self._on_chunk
        )

    def _on_chunk(self, samples: np.ndarray, progress: float) -> int:
        if self._stop.is_set():
            return _STOP
        # The array belongs to sherpa-onnx and changes after the callback.
        self._player.enqueue(np.array(samples, dtype=np.float32), self.sample_rate)
        return _CONTINUE


def load_tts(
    key: str = DEFAULT_TTS,
    *,
    voice: str | None = None,
    sid: int = 0,
    speed: float = 1.0,
    cache: Path | None = None,
    player: AudioPlayer | None = None,
    num_threads: int = 1,
    progress: Progress | None = None,
    client: httpx.Client | None = None,
) -> SherpaTTS:
    """Download (when needed), load and return a synthesizer from the registry."""
    info = get(key)
    if info.kind != "tts":
        raise TTSError(f"{key} is a {info.kind} model, expected tts")
    paths = ensure_models([key], cache=cache, progress=progress, client=client)
    model_dir = paths[key]
    tn_dir = paths.get("tn-en")
    tts = build_tts(
        info,
        model_dir,
        lexicon=paths.get("lexicon-en-us"),
        text_normalisation=tn_dir / "english_tn.fst" if tn_dir is not None else None,
        num_threads=num_threads,
    )
    return SherpaTTS(
        tts,
        player=player if player is not None else AudioPlayer(),
        sid=voice_sid(model_dir, info.engine, voice, sid),
        speed=speed,
    )


def make_tts(
    settings: dict[str, object],
    *,
    key: str = DEFAULT_TTS,
    voice: str | None = None,
    player: AudioPlayer | None = None,
    num_threads: int = 1,
) -> Speaker:
    """Select the configured TTS engine, keeping sherpa-onnx as the default."""
    if settings.get("engine") == "voxcpm":
        from localdive.voice.voxcpm import VoxCPMTTS

        return VoxCPMTTS.from_settings(settings, player=player)
    return load_tts(key, voice=voice, player=player, num_threads=num_threads)
