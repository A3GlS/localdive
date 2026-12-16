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
_FIRST = 0.64
"""Seconds of the first reply from which the filter learns how late the echo is."""
_CLEAR = 0.35
"""A filter has to leave less than this share of the sound. With headphones the voice of the user
seems to fit the reply a little, too."""
_HAND = 320
"""Samples of the speaker that stay in hand, because the two devices do not run in step."""
_AUDIBLE = 1e-6
"""Mean square of the quietest sound that counts, -60 dB."""
_MARGIN = 4.0
"""Sound that is less than this much louder than the usual rest of the echo counts as rest."""
_LEAST = 0.01
"""The usual rest is never taken for less than this share of the echo, -20 dB."""
_FORGET = 1.005
"""How much the usual rest may grow with each block, because the room changes."""


_BEST, _LEARNING = 0, 1
"""The two copies."""


class EchoFilter:
    """The speaker reports to played(), the microphone asks reference() and then clean()."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._waiting = np.zeros(0, np.float32)
        self._hand = 0
        self._aligned = self._moved = False
        self._last, self._phase = 0.0, 0.0

        self._early: list[tuple[np.ndarray, np.ndarray]] = []
        self._silence = SAMPLE_RATE
        self._forget()
        self._rewind()

    def played(self, samples: np.ndarray, rate: int) -> None:
        """The speaker takes these samples now. Called on its audio thread."""
        line = np.append(self._last, samples)
        places = np.arange(self._phase, samples.size, rate / SAMPLE_RATE)
        self._last = line[-1]
        self._phase += places.size * rate / SAMPLE_RATE - samples.size
        block = np.interp(places, np.arange(line.size), line).astype(np.float32)
        with self._lock:
            self._waiting = np.append(self._waiting, block)
            self._hand = max(_HAND, block.size)
            if self._waiting.size > SAMPLE_RATE / 2:  # The microphone is off.
                self._waiting, self._aligned = block, False

    def reference(self, count: int) -> np.ndarray:
        """What the speaker took while the microphone recorded its last ``count`` samples."""
        with self._lock:
            if self._aligned:
                size = min(count, self._waiting.size)
                self._aligned = size == count
            else:
                self._waiting = self._waiting[-(count + self._hand) :]
                size = max(0, self._waiting.size - self._hand)
                self._aligned = self._moved = self._waiting.size >= self._hand > 0
            block, self._waiting = self._waiting[:size], self._waiting[size:]
        return np.concatenate([np.zeros(count - size, np.float32), block])

    def clean(self, heard: np.ndarray, reference: np.ndarray) -> list[np.ndarray]:
        """The blocks of the microphone without the echo, unchanged while localdive is silent.

        How late the echo is shows only after the start of the first reply. The blocks until
        then are held back and come together, so that nothing the user says is lost.
        """
        if self._moved:
            self._moved = False
            self._forget()
        self._silence = 0 if reference.any() else self._silence + heard.size
        over = self._silence > (_PARTS + 1) * _BLOCK
        if over and not self._early:
            return [heard]
        self._early.append((heard, reference))
        if self._heard < _FIRST:
            if _power(reference) > _AUDIBLE:
                self._heard += reference.size / SAMPLE_RATE
            if self._heard < _FIRST and not over:
                return []
            self._rewind()
            for pair in self._early:
                self._filter(*pair)
            self._rewind()
        early, self._early = self._early, []
        return [self._filter(*pair) for pair in early]

    def _forget(self) -> None:
        self._heard = 0.0
        self._weights = np.zeros((2, _PARTS, _BLOCK + 1), complex)
        self._loud = np.float64(0.0)
        self._left, self._echo = np.zeros(2), np.zeros(2)
        self._leak, self._gain = 1.0, 1.0

    def _rewind(self) -> None:
        """Back to the start of the reply, with what was learned."""
        self._before = np.zeros(_BLOCK)
        self._spectra = np.zeros((_PARTS, _BLOCK + 1), complex)

    def _filter(self, heard: np.ndarray, reference: np.ndarray) -> np.ndarray:
        parts = [
            self._filter_part(heard[at : at + _BLOCK], reference[at : at + _BLOCK])
            for at in range(0, heard.size, _BLOCK)
        ]
        return np.concatenate(parts).astype(np.float32)

    def _filter_part(self, heard: np.ndarray, reference: np.ndarray) -> np.ndarray:
        self._spectra = np.roll(self._spectra, 1, axis=0)
        self._spectra[0] = np.fft.rfft(np.concatenate([self._before, reference]))
        self._before = reference
        echo = np.fft.irfft((self._weights * self._spectra).sum(1))[:, _BLOCK:]
        rest = heard - echo

        power = (np.abs(self._spectra) ** 2).sum(0)
        error = np.fft.rfft(np.concatenate([np.zeros(_BLOCK), rest[_LEARNING]]))
        step = np.fft.irfft(
            np.conj(self._spectra) * (error / (power + 0.01 * power.mean() + 1e-6)), axis=1
        )
        step[:, _BLOCK:] = 0.0
        self._weights[_LEARNING] += np.fft.rfft(step, axis=1)

        self._loud = _smooth(self._loud, heard)
        self._left = _smooth(self._left, rest)
        self._echo = _smooth(self._echo, echo)
        if self._left[_BEST] > 1.5 * self._loud + _AUDIBLE:
            # The echo is not there any more, the user may wear headphones now.
            self._weights[_BEST], self._left[_BEST], self._echo[_BEST] = 0.0, self._loud, 0.0
        if self._left[_LEARNING] < min(0.9 * self._left[_BEST], _CLEAR * self._loud):
            self._copy(_LEARNING, _BEST)
        elif self._left[_LEARNING] > 2.0 * self._left[_BEST] + _AUDIBLE:
            self._copy(_BEST, _LEARNING)
        return self._hide_rest(rest[_BEST])

    def _copy(self, source: int, target: int) -> None:
        for values in (self._weights, self._left, self._echo):
            values[target] = values[source]

    def _hide_rest(self, rest: np.ndarray) -> np.ndarray:
        """Silence what the filter leaves over, unless somebody speaks above it."""
        left, echo = self._left[_BEST], self._echo[_BEST]
        if echo > _AUDIBLE:
            self._leak = min(1.0, max(_LEAST, left / echo), self._leak * _FORGET)
        before = self._gain
        self._gain = max(0.0, 1.0 - _MARGIN * self._leak * echo / (left + 1e-12))
        return rest * np.linspace(before, self._gain, _BLOCK)


def _power(sound: np.ndarray) -> np.ndarray:
    return np.mean(np.square(sound), axis=-1)


def _smooth(mean: np.ndarray, sound: np.ndarray) -> np.ndarray:
    return 0.9 * mean + 0.1 * _power(sound)
