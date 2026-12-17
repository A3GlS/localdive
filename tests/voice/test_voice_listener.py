from __future__ import annotations

import queue
import time
from collections.abc import Callable

import numpy as np
import pytest

from localdive.voice import listener as listener_module
from localdive.voice.audio import AudioError
from localdive.voice.echo import EchoFilter
from localdive.voice.listener import Listener, Sentences

BLOCK = 512
SECOND = 16_000 / BLOCK
"""Blocks in one second."""


class FakeDetector:
    """A loud block is speech."""

    def __init__(self) -> None:
        self.resets = 0

    def is_speech(self, block: np.ndarray) -> bool:
        return float(np.abs(block).max()) > 0.05

    def reset(self) -> None:
        self.resets += 1


class FakeUtterance:
    """Hears a word in every block whose value is in WORDS."""

    WORDS = {0.1: "open", 0.2: "the", 0.3: "mail", 0.4: "stop"}

    def __init__(self) -> None:
        self.heard: list[str] = []
        self.blocks = 0

    def feed(self, samples: np.ndarray) -> str:
        self.blocks += 1
        word = self.WORDS.get(round(float(samples[0]), 2))
        if word and (not self.heard or self.heard[-1] != word):
            self.heard.append(word)
        return " ".join(self.heard)

    def text(self) -> str:
        return " ".join(self.heard)


class FakeRecognizer:
    def __init__(self) -> None:
        self.utterances: list[FakeUtterance] = []

    def begin(self) -> FakeUtterance:
        self.utterances.append(FakeUtterance())
        return self.utterances[-1]


class Ear:
    """Sentences with a script of sounds: say(0.1, seconds) or quiet(seconds)."""

    def __init__(self, **options: object) -> None:
        self.events: list[tuple[str, object]] = []
        self.recognizer = FakeRecognizer()
        self.sentences = Sentences(
            self.recognizer,
            FakeDetector(),
            lambda kind, value: self.events.append((kind, value)),
            complete=lambda text: text == "stop",
            **options,
        )

    def say(self, value: float, seconds: float = 0.2) -> Ear:
        for _ in range(round(seconds * SECOND)):
            self.sentences.feed(np.full(BLOCK, value, dtype=np.float32))
        return self

    def quiet(self, seconds: float) -> Ear:
        return self.say(0.0, seconds)

    def of(self, kind: str) -> list[object]:
        return [value for name, value in self.events if name == kind]


def test_a_sentence_ends_after_a_pause_and_is_reported_once() -> None:
    ear = Ear()
    ear.quiet(1).say(0.1).say(0.2).say(0.3).quiet(0.7)
    assert ear.of("final") == []
    ear.quiet(1)
    assert ear.of("final") == ["open the mail"]
    assert ear.of("partial") == ["open", "open the", "open the mail"]
    assert ear.of("start") == [pytest.approx(0.1)]
    assert len(ear.recognizer.utterances) == 1


def test_a_short_pause_does_not_cut_a_sentence() -> None:
    ear = Ear()
    ear.say(0.1).quiet(0.6).say(0.3).quiet(1)
    assert ear.of("final") == ["open mail"]


def test_a_complete_command_does_not_wait_for_the_long_pause() -> None:
    ear = Ear()
    ear.say(0.4).quiet(0.4)
    assert ear.of("final") == ["stop"]


def test_the_beginning_of_the_first_word_is_kept() -> None:
    ear = Ear()
    # 0.04 is too quiet for the detector but belongs to the first word.
    ear.quiet(2).say(0.04, 0.3).say(0.1)
    utterance = ear.recognizer.utterances[0]
    assert utterance.blocks == pytest.approx((0.5 + 0.2) * SECOND, abs=2)


def test_two_sentences_do_not_share_audio() -> None:
    ear = Ear()
    ear.say(0.1).quiet(1).say(0.3).quiet(1)
    assert ear.of("final") == ["open", "mail"]


def test_talking_without_a_pause_is_cut_after_a_while(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(listener_module, "LONGEST", 2.0)
    ear = Ear()
    ear.say(0.1, 2.5)
    assert ear.of("final") == ["open"]


def test_push_to_talk_hears_only_while_the_key_is_down() -> None:
    ear = Ear(hands_free=False)
    ear.say(0.1, 1)
    assert ear.recognizer.utterances == []
    ear.sentences.hold(True)
    ear.say(0.2).quiet(2).say(0.3)  # a pause does not end it
    assert ear.of("final") == []
    ear.sentences.hold(False)
    ear.say(0.4, 0.1).quiet(0.3)  # the end of the last word comes after the key
    assert ear.of("final") == ["open the mail stop"]
    ear.say(0.1, 1)
    assert len(ear.recognizer.utterances) == 1


def test_reset_forgets_the_running_sentence() -> None:
    ear = Ear()
    ear.say(0.1)
    ear.sentences.reset()
    ear.quiet(2)
    assert ear.of("final") == []


class FakeMicrophone:
    made: list[FakeMicrophone] = []
    error: AudioError | None = None

    def __init__(self, on_block: Callable[[np.ndarray], None], device: object = None) -> None:
        self.on_block = on_block
        self.device = device
        self.is_open = False
        self.opens = 0
        FakeMicrophone.made.append(self)

    def open(self) -> None:
        if FakeMicrophone.error is not None:
            raise FakeMicrophone.error
        self.is_open = True
        self.opens += 1

    def close(self) -> None:
        self.is_open = False


@pytest.fixture
def microphone(monkeypatch: pytest.MonkeyPatch) -> type[FakeMicrophone]:
    FakeMicrophone.made, FakeMicrophone.error = [], None
    monkeypatch.setattr(listener_module, "Microphone", FakeMicrophone)
    monkeypatch.setattr(listener_module, "refresh_devices", lambda: None)
    monkeypatch.setattr(listener_module, "_DEVICE_TIMEOUT", 0.05)
    return FakeMicrophone


def make_listener(events: queue.SimpleQueue, echo: EchoFilter | None = None) -> Listener:
    def on_event(kind: str, value: object) -> None:
        if kind != "level":
            events.put((kind, value))

    sentences = Sentences(FakeRecognizer(), FakeDetector(), on_event)
    return Listener(sentences, on_event, echo or EchoFilter(), device=2)


def test_listener_does_not_hear_what_the_speaker_plays(microphone: type[FakeMicrophone]) -> None:
    class FakeEcho(EchoFilter):
        def reference(self, count: int) -> np.ndarray:
            return np.full(count, 0.4, dtype=np.float32)

        def clean(self, heard: np.ndarray, reference: np.ndarray) -> list[np.ndarray]:
            return [heard - reference]

    events: queue.SimpleQueue = queue.SimpleQueue()
    listener = make_listener(events, FakeEcho())
    for value in [0.4] * 6 + [0.5] * 6 + [0.4] * 30:
        microphone.made[0].on_block(np.full(BLOCK, value, dtype=np.float32))
    assert events.get(timeout=1)[0] == "start"
    assert events.get(timeout=1) == ("partial", "open")
    assert events.get(timeout=1) == ("final", "open")
    listener.close()


def test_listener_hears_mutes_and_closes(microphone: type[FakeMicrophone]) -> None:
    events: queue.SimpleQueue = queue.SimpleQueue()
    listener = make_listener(events)
    device = microphone.made[0]
    assert device.device == 2
    for value in [0.1] * 6 + [0.0] * 30:
        device.on_block(np.full(BLOCK, value, dtype=np.float32))
    assert events.get(timeout=1)[0] == "start"
    assert events.get(timeout=1) == ("partial", "open")
    assert events.get(timeout=1) == ("final", "open")

    listener.mute(True)
    deadline = time.monotonic() + 1
    while device.is_open and time.monotonic() < deadline:
        time.sleep(0.005)
    assert not device.is_open
    time.sleep(0.15)
    assert not device.is_open  # silence is wanted now
    listener.mute(False)
    while not device.is_open and time.monotonic() < deadline:
        time.sleep(0.005)
    assert device.is_open
    listener.close()
    listener._thread.join(1)
    assert not listener._thread.is_alive()


def test_listener_without_a_microphone_says_so_at_once(microphone: type[FakeMicrophone]) -> None:
    microphone.error = AudioError("No input device")
    with pytest.raises(AudioError, match="No input device"):
        make_listener(queue.SimpleQueue())


def test_a_lost_microphone_is_reported_once_and_found_again(
    microphone: type[FakeMicrophone],
) -> None:
    events: queue.SimpleQueue = queue.SimpleQueue()
    listener = make_listener(events)
    try:
        microphone.error = AudioError("Device unavailable")
        assert events.get(timeout=1) == ("microphone", "Device unavailable")
        with pytest.raises(queue.Empty):
            events.get(timeout=0.2)
        microphone.error = None
        time.sleep(0.1)
        microphone.made[0].on_block(np.zeros(BLOCK, dtype=np.float32))
        assert events.get(timeout=1) == ("microphone", "")
    finally:
        listener.close()


def test_a_microphone_without_sound_is_reported(microphone: type[FakeMicrophone]) -> None:
    events: queue.SimpleQueue = queue.SimpleQueue()
    listener = make_listener(events)
    try:
        assert events.get(timeout=1) == ("microphone", "it delivers no sound")
        assert microphone.made[0].opens >= 2
    finally:
        listener.close()
