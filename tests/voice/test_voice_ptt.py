import numpy as np

from localdive.events import EventBus
from localdive.voice.ptt import NullSource, PushToTalk, State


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


class FakeSource:
    def __init__(self, seconds: float = 1.0) -> None:
        self.seconds = seconds
        self.starts = 0
        self.stops = 0

    def start(self, max_seconds: float | None = None) -> None:
        self.starts += 1

    def stop(self) -> tuple[np.ndarray, int]:
        self.stops += 1
        return np.zeros(int(self.seconds * 16_000), dtype=np.float32), 16_000


class Recorder:
    """Collects bus events and state changes for one test."""

    def __init__(self, stt: FakeSTT, source: FakeSource) -> None:
        self.bus = EventBus()
        self.events: list[tuple[str, dict]] = []
        self.states: list[State] = []
        self.bus.on("transcript", lambda **data: self.events.append(("transcript", data)))
        self.bus.on("error", lambda **data: self.events.append(("error", data)))
        self.ptt = PushToTalk(stt, source, bus=self.bus)
        self.ptt.on_state = self.states.append


def test_hold_and_release_runs_the_full_cycle() -> None:
    rec = Recorder(FakeSTT("  open settings  "), FakeSource(seconds=1.0))
    ptt = rec.ptt

    assert ptt.state is State.IDLE
    assert ptt.press() is True
    assert ptt.state is State.LISTENING
    assert ptt.press() is False  # a second press while listening changes nothing
    ptt.release()

    assert ptt.state is State.IDLE
    assert ptt.last_transcript == "open settings"
    assert rec.events == [("transcript", {"text": "open settings", "final": True})]
    assert rec.states == [State.LISTENING, State.TRANSCRIBING, State.IDLE]


def test_release_stops_the_source_and_passes_the_audio_to_stt() -> None:
    stt = FakeSTT()
    source = FakeSource(seconds=0.5)
    rec = Recorder(stt, source)
    rec.ptt.on_state = None

    rec.ptt.press()
    rec.ptt.release()

    assert source.starts == 1
    assert source.stops == 1
    assert stt.calls == [(8_000, 16_000)]


def test_short_take_is_dropped() -> None:
    stt = FakeSTT()
    rec = Recorder(stt, FakeSource(seconds=0.1))

    rec.ptt.press()
    rec.ptt.release()

    assert stt.calls == []
    assert rec.events == []
    assert rec.ptt.state is State.IDLE
    assert rec.ptt.last_transcript is None


def test_empty_transcript_is_not_published() -> None:
    rec = Recorder(FakeSTT("   "), FakeSource())

    rec.ptt.press()
    rec.ptt.release()

    assert rec.events == []
    assert rec.ptt.last_transcript is None


def test_release_and_cancel_outside_a_take_do_nothing() -> None:
    source = FakeSource()
    rec = Recorder(FakeSTT(), source)

    rec.ptt.release()
    rec.ptt.cancel()

    assert source.stops == 0
    assert rec.states == []


def test_cancel_drops_the_take() -> None:
    source = FakeSource()
    rec = Recorder(FakeSTT(), source)

    rec.ptt.press()
    rec.ptt.cancel()
    rec.ptt.release()

    assert rec.ptt.state is State.IDLE
    assert source.stops == 1
    assert rec.states == [State.LISTENING, State.IDLE]


def test_transcription_error_is_reported_on_the_bus() -> None:
    stt = FakeSTT()
    stt.error = RuntimeError("model exploded")
    rec = Recorder(stt, FakeSource())

    rec.ptt.press()
    rec.ptt.release()

    assert rec.events == [("error", {"message": "model exploded"})]
    assert rec.ptt.state is State.IDLE
    assert rec.states[-1] is State.IDLE


def test_submit_transcribes_a_vad_utterance_and_keeps_listening() -> None:
    rec = Recorder(FakeSTT("next step"), NullSource())
    samples = np.zeros(8_000, dtype=np.float32)

    assert rec.ptt.press() is True
    assert rec.ptt.submit(samples, 16_000) == "next step"
    assert rec.ptt.state is State.LISTENING
    assert rec.events == [("transcript", {"text": "next step", "final": True})]
    assert rec.states == [State.LISTENING, State.TRANSCRIBING, State.LISTENING]

    rec.ptt.cancel()
    assert rec.ptt.state is State.IDLE
    assert rec.ptt.submit(samples, 16_000) == "next step"
    assert rec.ptt.state is State.IDLE


def test_custom_minimum_take_length() -> None:
    stt = FakeSTT()
    ptt = PushToTalk(stt, FakeSource(seconds=2.0), bus=EventBus(), min_seconds=3.0)

    ptt.press()
    ptt.release()

    assert stt.calls == []
