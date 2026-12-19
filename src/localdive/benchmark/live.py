"""Opt-in guided benchmark using the configured local duplex session."""

from __future__ import annotations

import queue
import time
from collections.abc import Callable
from typing import Any

from localdive.benchmark.duplex import METRICS, PHASES, Stamp, measure, report, result, stamp
from localdive.session.events import Event

INSTRUCTIONS = {
    "answer": "Speak a short question that can be answered verbally.",
    "action": "Ask to click a visible button. Desktop input is disabled for this run.",
    "interrupt": ("Ask for a long spoken answer. When it begins, interrupt by saying 'stop'."),
}


def collect(subscriber: queue.SimpleQueue[Event], phase: str, timeout: float) -> dict[str, Any]:
    """Collect one guided attempt, retaining only allowlisted event metadata."""
    events: list[Stamp] = []
    item: str | None = None
    response: str | None = None
    interrupt_item: str | None = None
    audio_started = False
    interrupted = False
    deadline = time.monotonic() + timeout
    while (remaining := deadline - time.monotonic()) > 0:
        try:
            event = subscriber.get(timeout=remaining)
        except queue.Empty:
            break
        entry = stamp(event)
        if entry is None:
            continue
        if entry.type == "error":
            events.append(entry)
            return result(phase, events, "failed")
        if entry.type == "input_audio.speech_started" and entry.item:
            if item is None:
                item = entry.item
                events.append(entry)
            elif phase == "interrupt" and audio_started and interrupt_item is None:
                interrupt_item = entry.item
                events.append(entry)
            continue
        if entry.item and entry.item in {item, interrupt_item}:
            events.append(entry)
            if entry.type == "response.created" and entry.item == item:
                expected = "act" if phase == "action" else "answer"
                if entry.route != expected:
                    return result(phase, events, "failed")
                response = entry.response
            if entry.type == "transcript.final" and entry.item == interrupt_item and interrupted:
                return result(phase, events, "completed")
            continue
        if response is None or entry.response != response:
            continue
        events.append(entry)
        if phase == "action" and entry.type == "computer.command.results":
            if METRICS[2] in measure(events):
                return result(phase, events, "completed")
            if entry.failed:
                return result(phase, events, "failed")
        if entry.type == "response.audio.started":
            audio_started = True
        if phase == "interrupt" and entry.type == "response.audio.stopped":
            interrupted = entry.interrupted and interrupt_item is not None
            if not interrupted:
                return result(phase, events, "failed")
        elif entry.type == "response.done":
            if phase == "interrupt" and interrupted:
                continue
            failed = entry.failed or phase == "interrupt"
            return result(phase, events, "failed" if failed else "completed")
    return result(phase, events, "timeout")


def set_muted(session: Any, subscriber: queue.SimpleQueue[Event], muted: bool) -> None:
    """Wait for the session loop to apply the microphone state before proceeding."""
    requested = time.monotonic()
    session.set_mic_muted(muted)
    deadline = requested + 5
    while (remaining := deadline - time.monotonic()) > 0:
        try:
            event = subscriber.get(timeout=remaining)
        except queue.Empty:
            break
        if (
            event.ts >= requested
            and event.type == "session.state"
            and event.data.get("mic_muted") is muted
        ):
            return
    raise RuntimeError("session did not acknowledge the microphone state")


def session_voice_models(config: dict[str, Any]) -> tuple[dict[str, str], dict[str, str | None]]:
    """Return the resolved voice registry keys and SHA-256 hashes for a session config."""
    from localdive.config import resolve_voice
    from localdive.voice import models

    resolved = resolve_voice(config)
    selected = {
        "stt": resolved["stt"],
        "tts": resolved["tts"],
        "vad": models.DEFAULT_VAD,
    }
    hashes = {
        kind: models.MODELS[key].sha256 if key in models.MODELS else None
        for kind, key in selected.items()
    }
    return selected, hashes


def live_run(
    warmup: int,
    runs: int,
    timeout: float,
    notify: Callable[[str], None],
    ready: Callable[[], str] = input,
    *,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    from localdive import api
    from localdive.config import load_config, resolve_decider
    from localdive.session.duplex import create_local_session

    if config is None:
        config = load_config()
    # The benchmark must never perform desktop input, even if the saved config allows it.
    config["dry_run"] = True
    config["allow_risky"] = False
    config["action_log"] = False
    config["listen"]["barge_in"] = "always"
    api.configure(config)
    session = create_local_session(config, listen_mode="always", reply_voice=True)
    subscriber = session.bus.subscribe()
    attempts: list[list[dict[str, Any]]] = [[], []]
    try:
        session.start()
        while True:
            try:
                startup_event = subscriber.get_nowait()
            except queue.Empty:
                break
            if startup_event.type == "error":
                raise RuntimeError(
                    "session startup failed; check microphone and model configuration"
                )
        set_muted(session, subscriber, True)
        for cycle in range(warmup + runs):
            for phase in PHASES:
                group = "warm-up" if cycle < warmup else "measured"
                notify(f"{group} {cycle + 1}: {INSTRUCTIONS[phase]} Press Enter when ready.")
                ready()
                set_muted(session, subscriber, False)
                notify("Begin.")
                attempt = collect(subscriber, phase, timeout)
                set_muted(session, subscriber, True)
                attempts[int(cycle >= warmup)].append(attempt)
                if attempt["status"] != "completed" or phase in {"action", "interrupt"}:
                    session.cancel()
    finally:
        session.stop()
    data = report("real", attempts[0], attempts[1])
    data["configured_components"] = {
        section: {
            key: value
            for key in ("runtime", "engine", "model", "adapter", "voice")
            if isinstance(value := config.get(section, {}).get(key), str)
        }
        for section in ("brain", "decider", "eyes", "stt", "tts")
        if isinstance(config.get(section), dict)
    }
    decider = resolve_decider(config)
    data["configured_components"]["decider"] = {
        key: decider[key] for key in ("runtime", "model") if isinstance(decider.get(key), str)
    }
    data["session_voice_models"], data["voice_model_sha256"] = session_voice_models(config)
    return data
