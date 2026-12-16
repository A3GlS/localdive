# Duplex sessions

localdive can listen while it answers and acts. A session accepts speech and typed requests, routes each request, streams reply text to the overlay, and keeps the microphone active during desktop actions. Reply speech is optional. Nothing leaves the machine unless you configure a remote model endpoint.

## Request flow

1. Silero VAD marks the start and end of an utterance.
2. The configured STT model produces a final transcript. Fast STT setups can also enable partial transcripts.
3. The decision model routes the request to `act`, `answer`, `ask` or `show`.
4. An action request runs through the decision loop. The session publishes each command before input and publishes its result afterward.
5. An answer streams text as the language model produces it. TTS receives complete sentences while the remaining text continues to stream.
6. Every response ends with `response.text.done` and `response.done`.

The screen sampler starts paused and captures at most once per second during speech or a task. It stores one frame and a changed flag, so the decider and Deixis can use recent screen context without waiting for a new capture. Sampling pauses again after 30 seconds without activity. Quiet idle listening runs VAD only.

## Long-lived sessions

`localdive up` owns one private instance for the current user. A second `localdive up` brings the existing bar forward and exits instead of starting another microphone or agent. Requests share conversation context until the running process exits. A failed request publishes an `error` and a failed `response.done`; the session logs the exception and remains ready for the next request.

Run `localdive stop` to end the current instance. Instance commands use an authenticated loopback socket and a state file in a user-only directory. The socket never listens on a LAN interface.

## Interruptions and corrections

Speech can interrupt TTS while the microphone stays open. `barge_in = "auto"` applies a higher audio threshold during playback. `barge_in = "always"` interrupts on any VAD speech start. `barge_in = "off"` ignores speech during playback.

The following complete utterances cancel the active task:

`stop`, `cancel`, `wait`, `dur`, `durdur`, `iptal`, `stopp`, `abbrechen`, `halt`

Any other utterance during a task cancels that task and starts a correction with this context:

```text
Previous request: <old request>; correction: <new request>
```

The actuator checks cancellation between actions. A blocking operating-system call can delay cancellation until that call returns.

## Echo handling

localdive does not include acoustic echo cancellation. During TTS playback it raises the VAD gate in automatic mode and compares the final transcript with the sentence being spoken. A transcript with token overlap of 0.6 or more is treated as speaker echo and dropped.

Use headphones for reliable hands-free interruption. Speakers, room acoustics and microphone placement can still cause false interruptions or missed speech.

## Event contract

`localdive.session.events.Event` has three fields: `type`, `data` and `ts`. `ts` comes from `time.monotonic()`. `EventBus.subscribe()` returns a thread-safe `queue.SimpleQueue`. `EventBus.stream()` provides the same events to asyncio consumers.

| Event | Data |
|---|---|
| `session.state` | `listening`, `speaking`, `acting`, `mic_muted`, `reply_voice` booleans |
| `input_audio.level` | `rms`, from 0 to 1 |
| `input_audio.speech_started` | `item_id` |
| `input_audio.speech_stopped` | `item_id` |
| `transcript.partial` | `item_id`, `text` |
| `transcript.final` | `item_id`, `text` |
| `input_text` | `item_id`, `text` |
| `response.created` | `response_id`, `item_id`, `route` |
| `response.text.delta` | `response_id`, `delta` |
| `response.text.done` | `response_id`, `text` |
| `response.audio.started` | `response_id` |
| `response.audio.stopped` | `response_id`, `reason` (`done` or `interrupted`) |
| `computer.commands` | `response_id`, `commands` |
| `computer.command.results` | `response_id`, `results` |
| `pointer.show` | `x`, `y`, `label` in global screen pixels |
| `pointer.hide` | Empty data object |
| `confirm.request` | `response_id`, `prompt`, `options` |
| `response.done` | `response_id`, `status` (`completed`, `cancelled`, `failed` or `asked`) |
| `error` | `message` |

Each item in `computer.commands.commands` has `id`, `kind` and `label`. Optional fields are `x`, `y`, `text` and `confidence`. Command kinds are `click`, `double_click`, `right_click`, `type`, `key`, `scroll`, `wait`, `eyes`, `done` and `ask`.

Each item in `computer.command.results.results` has `id` and `ok`. Failed commands can add `error`.

## Headless event stream

Run the session without Qt:

```sh
localdive up --headless --listen always --voice
```

Standard output contains one JSON event per line. This form is intended for local process supervision, tests and integrations. Instance control still uses its authenticated loopback-only socket.

Use `--no-voice` for typed requests and text replies; without `--listen` it also turns the microphone off, and it needs no speech models. Add `--listen always` or `--listen push_to_talk` to keep the microphone and disable only the spoken replies. See [CLI](cli.md) and [configuration](configuration.md) for all settings.
