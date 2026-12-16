"""Takes the voice of localdive out of the microphone signal.

Without headphones the microphone hears every reply, and what the user says over it reaches the
recognizer mixed with it. The filter learns how the room changes what the speaker plays, and
subtracts that. It is the partitioned filter in the frequency domain of Soo and Pang (1990), with
two copies as Ochiai (1977) proposed: one learns all the time, also wrong things while the user
speaks, and replaces the other only when it removes more.
"""

from __future__ import annotations

import threading

import numpy as np

from localdive.voice.audio import SAMPLE_RATE

_BLOCK = 256
_PARTS = 25
"""Blocks of the past that the filter covers, 0.4 s: the delay of the devices and of the room."""
_MARGIN = 4.0
"""Sound that is less than this much louder than the usual rest of the echo counts as rest."""
_FORGET = 1.005
"""How much the usual rest may grow with each block, because the room changes."""


class EchoFilter:
    """The speaker reports to played(), the microphone asks reference() and then clean()."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._waiting = np.zeros(0, np.float32)
        self._hand = 0
        self._aligned = False
        self._last, self._phase = 0.0, 0.0

        self._active = 0
        self._before = np.zeros(_BLOCK)
        self._spectra = np.zeros((_PARTS, _BLOCK + 1), complex)
        self._learning = np.zeros_like(self._spectra)
        self._best = np.zeros_like(self._spectra)
        self._loud = self._left = self._left_learning = self._echo = 0.0
        self._leak, self._gain = 1.0, 1.0

    def played(self, samples: np.ndarray, rate: int) -> None:
        """The speaker takes these samples now. Called on its audio thread."""
        line = np.append(self._last, samples)
        places = np.arange(self._phase, samples.size, rate / SAMPLE_RATE)
        self._last = line[-1]
        self._phase += places.size * rate / SAMPLE_RATE - samples.size
        block = np.interp(places, np.arange(line.size), line).astype(np.float32)
        with self._lock:
            self._waiting = np.append(self._waiting, block)
            self._hand = block.size
            if self._waiting.size > SAMPLE_RATE / 2:  # The microphone is off.
                self._waiting, self._aligned = block, False

    def reference(self, count: int) -> np.ndarray:
        """What the speaker took while the microphone recorded its last ``count`` samples.

        Both devices take blocks of their own size, so one block of the speaker stays in hand.
        """
        with self._lock:
            if not self._aligned:
                self._waiting = self._waiting[-(count + self._hand) :]
            size = self._waiting.size - (0 if self._aligned else self._hand)
            size = max(0, min(count, size))
            block, self._waiting = self._waiting[:size], self._waiting[size:]
            self._aligned = size == count if self._aligned else self._waiting.size > 0
        return np.concatenate([np.zeros(count - size, np.float32), block])

    def clean(self, heard: np.ndarray, reference: np.ndarray) -> np.ndarray:
        """The microphone signal without the echo. Unchanged while localdive is silent."""
        if reference.any():
            self._active = _PARTS + 1
        if not self._active:
            return heard
        parts = [
            self._clean(heard[at : at + _BLOCK], reference[at : at + _BLOCK])
            for at in range(0, heard.size, _BLOCK)
        ]
        return np.concatenate(parts).astype(np.float32)

    def _clean(self, heard: np.ndarray, reference: np.ndarray) -> np.ndarray:
        self._active = max(0, self._active - 1)
        self._spectra = np.roll(self._spectra, 1, axis=0)
        self._spectra[0] = np.fft.rfft(np.concatenate([self._before, reference]))
        self._before = reference
        echo, learned = (
            np.fft.irfft((weights * self._spectra).sum(0))[_BLOCK:]
            for weights in (self._best, self._learning)
        )
        rest, error = heard - echo, heard - learned

        power = (np.abs(self._spectra) ** 2).sum(0)
        spectrum = np.fft.rfft(np.concatenate([np.zeros(_BLOCK), error]))
        step = np.fft.irfft(
            np.conj(self._spectra) * (spectrum / (power + 0.01 * power.mean() + 1e-6)), axis=1
        )
        step[:, _BLOCK:] = 0.0
        self._learning += np.fft.rfft(step, axis=1)

        self._loud = _smooth(self._loud, heard)
        self._left = _smooth(self._left, rest)
        self._left_learning = _smooth(self._left_learning, error)
        if self._left > self._loud:  # The devices started again, with another delay.
            self._best, self._left = np.zeros_like(self._best), self._loud
        if self._left_learning < 0.9 * self._left:
            self._best, self._left = self._learning.copy(), self._left_learning
        elif self._left_learning > 2.0 * self._left:
            self._learning, self._left_learning = self._best.copy(), self._left
        return self._hide_rest(rest, echo)

    def _hide_rest(self, rest: np.ndarray, echo: np.ndarray) -> np.ndarray:
        """Silence what the filter leaves over, unless somebody speaks above it."""
        self._echo = _smooth(self._echo, echo)
        self._leak = min(1.0, self._left / (self._echo + 1e-9), self._leak * _FORGET)
        usual = _MARGIN * self._leak * self._echo
        before, self._gain = self._gain, max(0.0, 1.0 - usual / (self._left + 1e-12))
        return rest * np.linspace(before, self._gain, _BLOCK)


def _smooth(mean: float, block: np.ndarray) -> float:
    return 0.9 * mean + 0.1 * float(np.mean(np.square(block)))
