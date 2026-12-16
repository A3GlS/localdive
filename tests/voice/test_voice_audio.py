import subprocess
import sys

import numpy as np
import pytest

from localdive.voice import audio
from localdive.voice.audio import AudioError, AudioPlayer, Recorder, list_devices


class FakeStream:
    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs
        self.started = False
        self.active = False
        self.stopped = False
        self.closed = False

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True
        self.active = False

    def close(self) -> None:
        self.closed = True


class FakePortAudio:
    """Stands in for the sounddevice module."""

    def __init__(self) -> None:
        self.inputs: list[FakeStream] = []
        self.outputs: list[FakeStream] = []
        self.played: list[tuple[np.ndarray, int]] = []
        self.stops = 0
        self.hold_output = False
        self.devices = [
            {
                "name": "Mic",
                "hostapi": 0,
                "max_input_channels": 2,
                "max_output_channels": 0,
                "default_samplerate": 48_000.0,
            },
            {
                "name": "Speakers",
                "hostapi": 0,
                "max_input_channels": 0,
                "max_output_channels": 2,
                "default_samplerate": 44_100.0,
            },
        ]
        self.default = type("Default", (), {"device": (0, 1)})()

    def InputStream(self, **kwargs: object) -> FakeStream:
        stream = FakeStream(**kwargs)
        self.inputs.append(stream)
        return stream

    def query_devices(self) -> list[dict]:
        return self.devices

    def query_hostapis(self) -> list[dict]:
        return [{"name": "Fake API"}]

    def play(self, samples: np.ndarray, samplerate: int, device: int | None = None) -> None:
        # A played chunk finishes at once unless the test asks for a long one.
        stream = FakeStream(samples=samples, samplerate=samplerate, device=device)
        stream.active = self.hold_output
        self.outputs.append(stream)
        self.played.append((samples, samplerate))

    def get_stream(self) -> FakeStream | None:
        return self.outputs[-1] if self.outputs else None

    def stop(self) -> None:
        self.stops += 1
        if self.outputs:
            self.outputs[-1].active = False


def test_voice_modules_import_without_an_audio_server() -> None:
    script = """
import builtins

class PortAudioError(Exception):
    pass

original_import = builtins.__import__

def blocked_import(name, *args, **kwargs):
    if name == "sounddevice":
        raise PortAudioError("Error initializing PortAudio: PulseAudio_Initialize failed")
    return original_import(name, *args, **kwargs)

builtins.__import__ = blocked_import
import localdive.voice.audio
import localdive.voice.ptt
import localdive.voice.session
import localdive.voice.tts
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


@pytest.fixture
def pa(monkeypatch: pytest.MonkeyPatch) -> FakePortAudio:
    fake = FakePortAudio()
    monkeypatch.setattr(audio, "_portaudio", lambda: fake)
    return fake


def test_list_devices(pa: FakePortAudio) -> None:
    devices = list_devices()

    assert [d.name for d in devices] == ["Mic", "Speakers"]
    assert (devices[0].index, devices[0].inputs, devices[0].outputs, devices[0].sample_rate) == (
        0,
        2,
        0,
        48_000.0,
    )
    assert devices[0].host_api == "Fake API"
    assert devices[0].default_input is True


def test_missing_sounddevice_module_is_reported_plainly(monkeypatch: pytest.MonkeyPatch) -> None:
    import builtins

    real_import = builtins.__import__

    def blocked(name: str, *args: object, **kwargs: object) -> object:
        if name == "sounddevice":
            raise ImportError("No module named 'sounddevice'")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked)
    monkeypatch.setattr(audio, "_sd_loaded", False)
    monkeypatch.setattr(audio, "_sd", None)

    with pytest.raises(AudioError) as info:
        list_devices()
    assert "localdive[voice] from source" in str(info.value)
    assert "https://github.com/EschatiaLabs/localdive#install" in str(info.value)
    assert "\n" not in str(info.value)


def test_portaudio_initialization_failure_is_an_audio_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import builtins

    real_import = builtins.__import__

    def blocked(name: str, *args: object, **kwargs: object) -> object:
        if name == "sounddevice":
            raise RuntimeError(
                "Error initializing PortAudio: PulseAudio_Initialize: Can't connect to server"
            )
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked)
    monkeypatch.setattr(audio, "_sd_loaded", False)
    monkeypatch.setattr(audio, "_sd", None)

    with pytest.raises(AudioError, match="PulseAudio_Initialize") as info:
        list_devices()

    assert "Can't connect to server" in str(info.value)


def test_recorder_opens_one_mono_16khz_stream(pa: FakePortAudio) -> None:
    recorder = Recorder(device=3)
    recorder.open()
    recorder.open()

    assert len(pa.inputs) == 1
    stream = pa.inputs[0]
    assert stream.started is True
    assert stream.kwargs["samplerate"] == 16_000
    assert stream.kwargs["channels"] == 1
    assert stream.kwargs["dtype"] == "float32"
    assert stream.kwargs["blocksize"] == 512
    assert stream.kwargs["device"] == 3


def test_recorder_keeps_only_what_was_captured_during_a_take(pa: FakePortAudio) -> None:
    recorder = Recorder()
    recorder.open()
    callback = pa.inputs[0].kwargs["callback"]
    blocks = [np.full((512, 1), value, dtype=np.float32) for value in (1, 2, 3, 4)]
    callback(blocks[0], 512, None, None)  # before the take
    recorder.start()
    callback(blocks[1], 512, None, None)
    callback(blocks[2], 512, None, None)
    samples, sample_rate = recorder.stop()
    callback(blocks[3], 512, None, None)  # after the take

    assert sample_rate == 16_000
    assert samples.tolist() == [2.0] * 512 + [3.0] * 512
    assert samples.dtype == np.float32
    assert recorder.active is False

    second, _ = recorder.stop()
    assert second.size == 0


def test_recorder_caps_the_take_length(pa: FakePortAudio) -> None:
    recorder = Recorder(max_seconds=0.064)
    recorder.open()
    callback = pa.inputs[0].kwargs["callback"]
    recorder.start(max_seconds=0.032)
    for value in range(5):
        callback(np.full((512, 1), value, dtype=np.float32), 512, None, None)

    samples, _ = recorder.stop()
    assert samples.size == 512


def test_recorder_forwards_every_block_to_on_chunk(pa: FakePortAudio) -> None:
    recorder = Recorder()
    seen: list[np.ndarray] = []
    recorder.on_chunk = seen.append
    recorder.open()
    callback = pa.inputs[0].kwargs["callback"]

    callback(np.full((512, 1), 7, dtype=np.float32), 512, None, None)

    assert len(seen) == 1
    assert seen[0].shape == (512,)


def test_recorder_close_stops_the_stream(pa: FakePortAudio) -> None:
    recorder = Recorder()
    recorder.open()
    recorder.start()

    recorder.close()

    assert pa.inputs[0].stopped is True
    assert pa.inputs[0].closed is True


def test_player_plays_chunks_in_order_then_returns_at_the_end(pa: FakePortAudio) -> None:
    player = AudioPlayer(device=1)
    player.begin()
    player.enqueue(np.ones(10, dtype=np.float32), 16_000)
    player.enqueue(np.zeros(5, dtype=np.float32), 24_000)
    player.end()

    player.drain()

    assert [(s.size, rate) for s, rate in pa.played] == [(10, 16_000), (5, 24_000)]
    assert pa.outputs[0].kwargs["device"] == 1
    assert pa.stops == 0


def test_player_drain_without_stop_flag_can_wait_for_chunks(pa: FakePortAudio) -> None:
    import threading

    player = AudioPlayer()
    player.begin()
    done = threading.Event()
    thread = threading.Thread(target=lambda: (player.drain(), done.set()))
    thread.start()

    assert not done.wait(0.1)
    player.enqueue(np.ones(10, dtype=np.float32), 16_000)
    player.end()
    assert done.wait(2.0)
    thread.join(1)
    assert len(pa.played) == 1


def test_player_stop_cuts_the_chunk_that_is_playing(pa: FakePortAudio) -> None:
    import threading

    # The fake output stays active until stop() is called, like a long chunk would.
    pa.hold_output = True
    player = AudioPlayer()
    player.begin()
    player.enqueue(np.ones(10, dtype=np.float32), 16_000)
    player.enqueue(np.ones(10, dtype=np.float32), 16_000)
    player.end()
    done = threading.Event()
    thread = threading.Thread(target=lambda: (player.drain(), done.set()))
    thread.start()

    assert not done.wait(0.1)
    player.stop()
    assert done.wait(2.0)
    thread.join(1)

    assert len(pa.played) == 1
    assert pa.stops == 1
    assert player.stopped is True


def test_player_begin_clears_old_chunks_and_the_stop_flag(pa: FakePortAudio) -> None:
    player = AudioPlayer()
    player.stop()
    assert player.stopped is True

    player.begin()
    player.enqueue(np.ones(10, dtype=np.float32), 16_000)
    player.end()

    assert player.stopped is False
    player.drain()
    assert len(pa.played) == 1
