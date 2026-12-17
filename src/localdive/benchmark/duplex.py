"""Measure duplex event intervals without retaining event payloads."""

from __future__ import annotations

import os
import platform
import statistics
from dataclasses import dataclass
from importlib import metadata
from typing import Any

from localdive.session.events import Event

METRICS = (
    "speech_to_transcript",
    "response_to_first_text",
    "command_to_result",
    "speech_to_interrupted_audio",
    "input_to_response_done",
)
PHASES = {
    "answer": (METRICS[0], METRICS[1], METRICS[4]),
    "action": (METRICS[2],),
    "interrupt": (METRICS[3],),
}
_EVENTS = {
    "input_audio.speech_started",
    "input_audio.speech_stopped",
    "input_text",
    "transcript.final",
    "response.created",
    "response.text.delta",
    "response.done",
    "computer.commands",
    "computer.command.results",
    "response.audio.started",
    "response.audio.stopped",
    "error",
}


@dataclass(frozen=True)
class Stamp:
    type: str
    ts: float
    item: str | None = None
    response: str | None = None
    commands: tuple[str, ...] = ()
    interrupted: bool = False
    failed: bool = False
    route: str | None = None


def stamp(event: Event) -> Stamp | None:
    """Discard all content immediately, retaining only correlation fields in memory."""
    if event.type not in _EVENTS:
        return None
    data = event.data
    commands = data.get("commands", ()) if event.type == "computer.commands" else ()
    if event.type == "computer.command.results":
        commands = data.get("results", ())
    return Stamp(
        event.type,
        event.ts,
        data.get("item_id"),
        data.get("response_id"),
        tuple(
            str(c["id"])
            for c in commands
            if isinstance(c, dict)
            and "id" in c
            and not (event.type == "computer.commands" and c.get("kind") in {"done", "ask"})
        ),
        data.get("reason") == "interrupted",
        data.get("status") in {"failed", "cancelled"}
        or (
            event.type == "computer.command.results"
            and any(isinstance(c, dict) and c.get("ok") is False for c in commands)
        ),
        data.get("route") if data.get("route") in ("act", "answer", "ask", "show") else None,
    )


def measure(events: list[Stamp]) -> dict[str, float]:
    """Return the first correctly correlated interval for each metric, in milliseconds."""
    values: dict[str, float] = {}
    speech: dict[str, float] = {}
    inputs: dict[str, float] = {}
    responses: dict[str, float] = {}
    response_inputs: dict[str, float] = {}
    commands: dict[tuple[str, str], float] = {}
    interrupted_at: float | None = None
    audio: set[str] = set()
    failed_responses = {e.response for e in events if e.failed and e.response}

    def record(metric: str, start: float, end: float) -> None:
        if end >= start:
            values.setdefault(metric, (end - start) * 1000)

    for e in events:
        if e.type == "input_audio.speech_started" and audio:
            interrupted_at = e.ts
        elif e.type == "input_audio.speech_stopped" and e.item:
            speech[e.item] = inputs[e.item] = e.ts
        elif e.type == "input_text" and e.item:
            inputs[e.item] = e.ts
        elif e.type == "transcript.final" and e.item in speech:
            record(METRICS[0], speech[e.item], e.ts)
        elif e.type == "response.created" and e.response:
            responses[e.response] = e.ts
            if e.item in inputs:
                response_inputs[e.response] = inputs[e.item]
        elif (
            e.type == "response.text.delta"
            and e.response in responses
            and e.response not in failed_responses
        ):
            record(METRICS[1], responses[e.response], e.ts)
        elif e.type == "computer.commands" and e.response:
            for command in e.commands:
                commands[(e.response, command)] = e.ts
        elif e.type == "computer.command.results" and e.response:
            for command in e.commands:
                start = commands.get((e.response, command))
                if start is not None and not e.failed:
                    record(METRICS[2], start, e.ts)
        elif e.type == "response.audio.started" and e.response:
            audio.add(e.response)
        elif e.type == "response.audio.stopped" and e.response:
            if e.interrupted and e.response in audio and interrupted_at is not None:
                record(METRICS[3], interrupted_at, e.ts)
            audio.discard(e.response)
            interrupted_at = None
        elif e.type == "response.done" and e.response in response_inputs and not e.failed:
            record(METRICS[4], response_inputs[e.response], e.ts)
    return values


def environment() -> dict[str, Any]:
    versions = {}
    for package in ("localdive", "numpy", "sherpa-onnx", "sounddevice"):
        try:
            versions[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            versions[package] = None
    return {
        "os": platform.system(),
        "os_version": platform.release(),
        "architecture": platform.machine(),
        "processor": platform.processor() or None,
        "logical_cpus": os.cpu_count(),
        "packages": versions,
    }


def percentile90(samples: list[float]) -> float:
    ordered = sorted(samples)
    position = (len(ordered) - 1) * 0.9
    low = int(position)
    return ordered[low] + (ordered[min(low + 1, len(ordered) - 1)] - ordered[low]) * (
        position - low
    )


def result(phase: str, events: list[Stamp], outcome: str) -> dict[str, Any]:
    values = measure(events)
    metrics = {
        name: {"status": "ok", "ms": values[name]}
        if name in values
        else {"status": outcome if outcome != "completed" else "failed", "ms": None}
        for name in PHASES[phase]
    }
    return {
        "phase": phase,
        "status": outcome,
        "metrics": metrics,
        "events": [{"type": e.type, "ts": e.ts} for e in events],
    }


def summary(attempts: list[dict[str, Any]]) -> dict[str, Any]:
    report = {}
    for name in METRICS:
        entries = [a["metrics"][name] for a in attempts if name in a["metrics"]]
        samples = [e["ms"] for e in entries if e["status"] == "ok"]
        report[name] = {
            "count": len(samples),
            "failed": sum(e["status"] == "failed" for e in entries),
            "timeouts": sum(e["status"] == "timeout" for e in entries),
            "median_ms": statistics.median(samples) if samples else None,
            "p90_ms": percentile90(samples) if samples else None,
        }
    return report


def report(
    mode: str, warmup: list[dict[str, Any]], measured: list[dict[str, Any]]
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "mode": mode,
        "clock": "monotonic_seconds",
        "environment": environment(),
        "warmup": {
            "summary": summary(warmup),
            "attempts": warmup,
            "phase_status": phase_status(warmup),
        },
        "measured": {
            "summary": summary(measured),
            "attempts": measured,
            "phase_status": phase_status(measured),
        },
    }


def phase_status(attempts: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    return {
        phase: {
            status: sum(a["phase"] == phase and a["status"] == status for a in attempts)
            for status in ("completed", "failed", "timeout")
        }
        for phase in PHASES
    }


def fake_run(warmup: int, runs: int) -> dict[str, Any]:
    from localdive.benchmark.simulated import run

    return run(warmup, runs)
