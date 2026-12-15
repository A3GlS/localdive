import time

import numpy as np
import pytest

from localdive.events import EventBus
from localdive.voice.ptt import State
from localdive.voice.session import VoiceSession, is_stop_phrase

KINDS = ("status", "error", "stop", "transcript")


def wait_for(condition, timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.01)
    return condition()


class Harness:
    def __init__(self, **kwargs: object) -> None:
        self.bus = EventBus()
        self.events: list[tuple[str, dict]] = []
        for kind in KINDS:
            self.bus.on(kind, self._record(kind))
        self.session = VoiceSession(bus=self.bus, **kwargs)  # type: ignore[arg-type]
        self.seen: list[str] = []

    def _record(self, kind: str):
        def handler(**data: object) -> None:
            self.events.append((kind, data))

        return handler

    def of(self, kind: str) -> list[dict]:
        return [data for name, data in self.events if name == kind]


@pytest.fixture
def harness(fake_stt, fake_recorder, fake_tts) -> Harness:
    h = Harness(stt=fake_stt, recorder=fake_recorder, tts=fake_tts)
    h.session.on_transcript = h.seen.append
    h.session.start()
    yield h
    h.session.close()


def test_start_opens_the_microphone_once(fake_stt, fake_recorder) -> None:
    session = VoiceSession(fake_stt, fake_recorder, bus=EventBus())
    session.start()
    session.start()
    assert fake_recorder.opened is True
    session.close()
    assert fake_recorder.opened is False
    session.close()  # idempotent


def test_press_barges_in_then_listens(harness: Harness, fake_tts, fake_recorder) -> None:
    harness.session.task_running = True

    harness.session.press()

    assert harness.of("stop") == [{"source": "voice", "reason": "barge-in"}]
    assert fake_tts.stops == 1
    assert harness.session.state is State.LISTENING
    assert {"text": "Listening"} in harness.of("status")

    fake_recorder.push(np.zeros(16_000, dtype=np.float32))
    harness.session.release()
    assert harness.session.state is State.IDLE
    assert harness.seen == ["open settings"]
    assert {"text": "open settings", "final": True} in harness.of("transcript")


def test_press_without_a_running_task_only_stops_speech(harness: Harness, fake_tts) -> None:
    harness.session.press()
    assert harness.of("stop") == []
    assert fake_tts.stops == 1


def test_spoken_stop_ends_the_task(harness: Harness, fake_tts) -> None:
    harness.session.task_running = True

    harness.bus.emit("transcript", text="Stop.", final=True)

    assert harness.of("stop") == [{"source": "voice", "reason": "barge-in"}]
    assert fake_tts.stops == 1
    assert harness.seen == ["Stop."]


def test_transcript_while_idle_does_not_emit_stop(harness: Harness) -> None:
    harness.bus.emit("transcript", text="stop", final=True)
    assert harness.of("stop") == []


def test_say_event_is_spoken_on_a_worker_thread(harness: Harness, fake_tts) -> None:
    harness.bus.emit("say", text="Opening settings")

    assert wait_for(lambda: fake_tts.texts == ["Opening settings"])
    assert wait_for(lambda: harness.session.speaking)
    assert {"text": "Speaking"} in harness.of("status")
    fake_tts.finish()
    assert wait_for(lambda: not harness.session.speaking)


def test_stop_event_cuts_speech_and_drops_the_take(harness: Harness, fake_tts) -> None:
    harness.bus.emit("say", text="A long explanation")
    assert wait_for(lambda: harness.session.speaking)
    harness.session.press()
    assert harness.session.state is State.LISTENING

    harness.bus.emit("stop", source="hotkey")

    assert fake_tts.stops == 2  # one for the barge-in, one for the stop event
    assert harness.session.state is State.IDLE
    assert wait_for(lambda: not harness.session.speaking)


def test_spoken_stop_cuts_speech(harness: Harness, fake_tts) -> None:
    harness.bus.emit("say", text="A long explanation")
    assert wait_for(lambda: harness.session.speaking)

    harness.bus.emit("transcript", text="stop", final=True)

    assert fake_tts.stops == 1


def test_stop_speaking_drops_queued_sentences(harness: Harness, fake_tts) -> None:
    harness.bus.emit("say", text="first")
    harness.bus.emit("say", text="second")
    assert wait_for(lambda: fake_tts.texts == ["first"])

    harness.session.stop_speaking()

    assert fake_tts.stops == 1
    assert wait_for(lambda: not harness.session.speaking)
    fake_tts.finish()
    time.sleep(0.05)
    assert fake_tts.texts == ["first"]


def test_speech_errors_are_reported(harness: Harness, fake_tts) -> None:
    def explode(text: str) -> None:
        raise RuntimeError("no voice")

    fake_tts.speak = explode  # type: ignore[method-assign]
    harness.bus.emit("say", text="hello")

    assert wait_for(lambda: harness.of("error") == [{"message": "no voice"}])


def test_close_unsubscribes_from_the_bus(harness: Harness, fake_tts) -> None:
    harness.session.close()

    harness.bus.emit("say", text="nobody is listening")
    harness.bus.emit("transcript", text="open settings", final=True)

    assert fake_tts.texts == []
    assert harness.seen == []


def test_custom_stop_words(fake_stt, fake_recorder) -> None:
    h = Harness(stt=fake_stt, recorder=fake_recorder, stop_words=("halt",))
    h.session.start()
    h.session.task_running = True
    try:
        h.bus.emit("transcript", text="halt", final=True)
        assert len(h.of("stop")) == 1
        h.bus.emit("transcript", text="stop", final=True)
        assert len(h.of("stop")) == 1
    finally:
        h.session.close()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("stop", True),
        (" Stop.", True),
        ("stop, stop", True),
        ("stop the music", False),
        ("", False),
    ],
)
def test_is_stop_phrase(text: str, expected: bool) -> None:
    assert is_stop_phrase(text) is expected


class FakeVad:
    def __init__(self, every: int = 1024) -> None:
        self.every = every
        self.fed = 0
        self.resets = 0
        self._speech = False

    @property
    def speech_detected(self) -> bool:
        return self._speech

    def feed(self, block: np.ndarray) -> list[np.ndarray]:
        self.fed += int(block.size)
        if self.fed >= self.every:
            self.fed = 0
            return [np.zeros(16_000, dtype=np.float32)]
        return []

    def reset(self) -> None:
        self.resets += 1
        self.fed = 0


def test_hands_free_mode_transcribes_vad_utterances(fake_stt, fake_recorder) -> None:
    vad = FakeVad()
    h = Harness(stt=fake_stt, recorder=fake_recorder, vad=vad)
    h.session.on_transcript = h.seen.append
    h.session.start()
    try:
        assert h.session.hands_free is True
        assert h.session.toggle() is None
        assert h.session.state is State.LISTENING
        assert fake_recorder.on_chunk is not None

        fake_recorder.on_chunk(np.zeros(512, dtype=np.float32))
        assert h.seen == []
        fake_recorder.on_chunk(np.zeros(512, dtype=np.float32))
        assert h.seen == ["open settings"]
        assert h.session.state is State.LISTENING

        h.session.toggle()
        assert h.session.state is State.IDLE
        assert vad.resets == 1
        fake_recorder.on_chunk(np.zeros(4096, dtype=np.float32))
        assert h.seen == ["open settings"]
    finally:
        h.session.close()


def test_hands_free_drops_echo_of_the_speakers(fake_stt, fake_recorder, fake_tts) -> None:
    vad = FakeVad()
    h = Harness(stt=fake_stt, recorder=fake_recorder, tts=fake_tts, vad=vad)
    h.session.on_transcript = h.seen.append
    h.session.start()
    try:
        h.session.toggle()
        h.bus.emit("say", text="Click the blue button")
        assert wait_for(lambda: h.session.speaking)

        vad._speech = True
        fake_recorder.on_chunk(np.zeros(1024, dtype=np.float32))
        assert h.seen == []
        assert fake_tts.stops == 1
        assert wait_for(lambda: not h.session.speaking)

        vad._speech = False
        fake_recorder.on_chunk(np.zeros(1024, dtype=np.float32))
        assert h.seen == ["open settings"]
    finally:
        h.session.close()
