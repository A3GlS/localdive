from __future__ import annotations

import numpy as np
import pytest

from localdive.voice.echo import EchoFilter

RATE, BLOCK = 16_000, 512


def voice(seconds: float, seed: int) -> np.ndarray:
    """Noise that gets louder and softer like syllables do."""
    noise = np.random.default_rng(seed).standard_normal(int(seconds * RATE))
    swing = np.sin(np.arange(noise.size) / RATE * 2 * np.pi * 3) ** 2
    return (0.1 * noise * swing).astype(np.float32)


def room(sound: np.ndarray, delay: float = 0.08) -> np.ndarray:
    """What the microphone hears of it: later, softer and with a short reverberation."""
    tail = np.random.default_rng(1).standard_normal(800) * np.exp(-np.arange(800) / 150) * 0.1
    tail[0] = 0.5
    echo = np.convolve(sound, tail)[: sound.size]
    return np.concatenate([np.zeros(int(delay * RATE)), echo])[: sound.size].astype(np.float32)


def hear(
    echo: EchoFilter, microphone: np.ndarray, speaker: np.ndarray, frames: int = 400
) -> np.ndarray:
    """Run both devices by the clock. The speaker takes ``frames`` samples at a time."""
    parts, sent = [], 0
    for start in range(0, microphone.size - BLOCK + 1, BLOCK):
        while sent <= start + BLOCK and sent < speaker.size:
            echo.played(speaker[sent : sent + frames], RATE)
            sent += frames
        parts.append(echo.clean(microphone[start : start + BLOCK], echo.reference(BLOCK)))
    return np.concatenate(parts)


def loudness(sound: np.ndarray) -> float:
    return 10 * np.log10(float(np.mean(np.square(sound))) + 1e-12)


@pytest.mark.parametrize("frames", [150, 400, 2048])
def test_the_reply_disappears_from_the_microphone(frames: int) -> None:
    reply = voice(6, seed=2)
    heard = room(reply, delay=0.15)
    clean = hear(EchoFilter(), heard, reply, frames)
    assert loudness(heard[2 * RATE :]) - loudness(clean[2 * RATE :]) > 20


def test_the_user_is_understood_over_the_reply() -> None:
    reply = voice(6, seed=2)
    user = np.zeros_like(reply)
    user[4 * RATE : 5 * RATE] = voice(1, seed=3)
    clean = hear(EchoFilter(), room(reply) + user, reply)
    said, kept = user[4 * RATE : 5 * RATE], clean[4 * RATE : 5 * RATE]
    assert loudness(said) - loudness(kept - said) > 10


def test_nothing_is_changed_while_localdive_is_silent() -> None:
    echo = EchoFilter()
    block = voice(0.032, seed=4)
    assert echo.clean(block, echo.reference(BLOCK)) is block
    reply = voice(2, seed=2)
    hear(echo, room(reply), reply)
    for _ in range(20):  # The echo can still be in the air for a moment.
        echo.clean(block, echo.reference(BLOCK))
    assert echo.clean(block, echo.reference(BLOCK)) is block


def test_another_delay_is_learned_again() -> None:
    """The speaker was closed between two replies, or the microphone was off for a while."""
    echo = EchoFilter()
    first, second = voice(4, seed=2), voice(6, seed=5)
    hear(echo, room(first), first)
    for start in range(0, 5 * RATE, 400):
        echo.played(second[start : start + 400], RATE)  # Nobody listens.
    heard = room(second, delay=0.12)
    clean = hear(echo, heard, second)
    assert loudness(heard[3 * RATE :]) - loudness(clean[3 * RATE :]) > 20


def test_the_rate_of_the_speaker_does_not_matter() -> None:
    echo = EchoFilter()
    tone = np.sin(np.arange(48_000) / 48_000 * 2 * np.pi * 440).astype(np.float32)
    parts = []
    for start in range(0, tone.size, 3 * BLOCK):
        echo.played(tone[start : start + 700], 48_000)
        echo.played(tone[start + 700 : start + 3 * BLOCK], 48_000)
        parts.append(echo.reference(BLOCK))
    played = np.concatenate(parts[2:])
    spectrum = np.abs(np.fft.rfft(played * np.hanning(played.size)))
    assert spectrum.argmax() * RATE / played.size == pytest.approx(440, abs=2)
