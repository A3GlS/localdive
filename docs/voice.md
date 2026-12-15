# Voice

localdive uses [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) for speech recognition, voice activity detection and speech synthesis. [sounddevice](https://python-sounddevice.readthedocs.io/) handles microphone input and playback through PortAudio. Processing runs on your machine.

The `localdive[all]` installation includes the voice extra. The manual extra is `localdive[voice]` when you build a smaller installation.

## Push-to-talk

Hold the push-to-talk key, speak, then release it to transcribe and send the request.

| Action | Windows and Linux | macOS |
|---|---|---|
| Push-to-talk | Ctrl+Alt+Space | Ctrl+Option+Space |
| Open the text box | Ctrl+Alt+L | Ctrl+Alt+L |
| Stop | Escape twice within 600 ms | Escape twice within 600 ms |

Takes shorter than 250 ms are discarded as accidental taps. The default recorder captures mono float32 audio at 16 kHz.

Start the desktop interface with:

```sh
localdive up
```

## Speech recognition

The voice registry includes these STT choices:

| Registry key | Model | Languages | License |
|---|---|---|---|
| `stt-moonshine-tiny-en` | Moonshine tiny, quantized | English | MIT |
| `stt-sense-voice` | SenseVoice small, int8 | Chinese, English, Japanese, Korean and Cantonese | Custom; see the FunAudioLLM/SenseVoiceSmall model card |

The default registry entry is `stt-moonshine-tiny-en`. Profile metadata in `src/localdive/models.toml` also records the exact STT tags listed in [models](models.md).

## Spoken replies

The default TTS registry entry is `tts-kokoro-en`, an English Kokoro v0.19 int8 model with 11 voices and an Apache-2.0 license. `tts-piper-amy` is the lighter English Piper option. Its package is MIT licensed, with dataset terms described by the model card.

Speech synthesis starts playback as chunks arrive. A stop interrupts the current sentence and clears queued speech.

## Interruption and hands-free input

Press the push-to-talk key or say "stop" to cut speech and stop the current task. New instructions also interrupt spoken output.

Hands-free mode uses Silero VAD to detect utterances. It is opt-in and does not provide an always-on wake word. Push-to-talk remains the default interaction.

## Model downloads and cache

The voice registry downloads missing assets on first use. Archives and data files are checked against published SHA-256 values before use. Models are stored below the `localdive/models` directory in the platformdirs user cache.

The registry includes the English lexicon and text normalization data required by Kokoro and Piper. Downloads resume from partial files where possible, and a checksum mismatch rejects the asset.

`localdive models pull` handles Ollama brain and eyes models. The default decider reuses the brain model. The command does not download the sherpa-onnx voice assets.

## Check audio support

```sh
localdive doctor --voice
```

The voice checks report missing voice extras, available input devices and a measured audio-device round trip. On macOS, grant **System Settings > Privacy & Security > Microphone** to the host app. On other systems, check the selected microphone and PortAudio installation when the doctor reports an audio-device error.

No microphone permission is needed for typed tasks. Voice tools called through MCP also require the local voice runtime and models to be attached to the running localdive session.
