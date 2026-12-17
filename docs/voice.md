# Voice

localdive uses [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) for speech recognition, voice activity detection and speech synthesis. [sounddevice](https://python-sounddevice.readthedocs.io/) handles microphone input and playback through PortAudio. Processing runs on your machine.

The `localdive[all]` installation includes the voice extra. The manual extra is `localdive[voice]` when you build a smaller installation.

## Listening modes

Always-listening mode is the default. Silero VAD segments complete utterances while the microphone stays open, including while localdive acts or speaks. Push-to-talk and microphone-off modes are available through configuration or `localdive up --listen`.

| Action | Windows and Linux | macOS |
|---|---|---|
| Talk or mute control | Ctrl+Alt+Space | Ctrl+Option+Space |
| Open the text box | Ctrl+Alt+L | Ctrl+Alt+L |
| Stop | Escape twice within 600 ms | Escape twice within 600 ms |

In push-to-talk mode, hold the talk key, speak, then release it. The default recorder captures mono float32 audio at 16 kHz.

Start the desktop interface with:

```sh
localdive up
```

## Speech recognition

The voice registry includes these STT choices:

| Registry key | Model | Languages | License |
|---|---|---|---|
| `stt-moonshine-tiny-en` | Moonshine tiny, quantized | English | MIT |
| `stt-gigaam-v4` | GigaAM v4 transducer, int8 | Russian and English | MIT |
| `stt-sense-voice` | SenseVoice small, int8 | Chinese, English, Japanese, Korean and Cantonese | Custom; see the FunAudioLLM/SenseVoiceSmall model card |

Set `listen.model` to `stt-gigaam-v4` for bilingual recognition. The pinned download is about 167 MB. Partial results decode the accumulated audio again.

The default registry entry is `stt-moonshine-tiny-en`. Profile metadata in `src/localdive/models.toml` also records the exact STT tags listed in [models](models.md).

## Spoken replies

The default TTS registry entry is `tts-kokoro-en`, an English Kokoro v0.19 int8 model with 11 voices and an Apache-2.0 license. `tts-piper-amy` is the lighter English Piper option. Its package is MIT licensed, with dataset terms described by the model card.

Sherpa-onnx speech synthesis starts playback as chunks arrive. A stop interrupts the current sentence and clears queued speech.

## VoxCPM

OpenBMB's [VoxCPM](https://github.com/OpenBMB/VoxCPM) is an Apache-2.0 speech engine with multilingual synthesis and voice cloning. It needs PyTorch and runs best on a GPU or Apple Silicon. The default model is `openbmb/VoxCPM2`.

Install the voice and VoxCPM extras:

```sh
uv tool install "localdive[voice,voxcpm] @ git+https://github.com/EschatiaLabs/localdive"
```

Select VoxCPM in `config.toml`:

```toml
[tts]
engine = "voxcpm"
model = "openbmb/VoxCPM2"
cfg_value = 2.0
inference_timesteps = 10
normalize = false
```

For continuation-style voice cloning, add `prompt_wav = "/path/to/speaker.wav"` and the exact `prompt_text` transcript. VoxCPM2 also accepts `reference_wav` for reference-only cloning. The other generation settings are `min_len`, `max_len`, `denoise`, `retry_badcase`, `retry_badcase_max_times` and `retry_badcase_ratio_threshold`. Set `denoise = true` to load and use the denoiser for prompt or reference audio.

The first use downloads the model weights. VoxCPM generates a complete waveform before playback, and stop interrupts playback.

## Interruption and echo handling

Speech can interrupt reply audio while the microphone stays open. A stop word cancels the current task. Any other utterance cancels it and starts a correction with the previous request as context.

There is no acoustic echo cancellation. Automatic barge-in uses a higher VAD threshold during TTS and drops transcripts that closely match the sentence being played. Use headphones for reliable hands-free interruption. See [duplex sessions](duplex.md) for settings, event order and current limits.

## Model downloads and cache

Download the speech models before the first use:

```sh
localdive models pull voice
```

The command downloads only what is missing for the configured voices. Archives and data files are checked against published SHA-256 values before use. Models are stored below the `localdive/models` directory in the platformdirs user cache.

The registry includes the English lexicon and text normalization data required by Kokoro and Piper. Downloads resume from partial files where possible, and a checksum mismatch rejects the asset.

## Check audio support

```sh
localdive doctor --voice
```

The voice checks report missing voice extras, missing speech models, the microphones and a measured audio round trip. On macOS, grant **System Settings > Privacy & Security > Microphone** to the host app. On other systems, check the selected microphone and PortAudio installation when the doctor reports an audio-device error.

No microphone permission is needed for typed tasks. The MCP tools `say` and `listen` need the voice extra and the speech models on the same machine.
