"""Apply fitted temperatures to legal answer probabilities."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from importlib import resources
from pathlib import Path
from typing import cast

EPS = 1e-12


def _valid_temperature(value: object) -> float | None:
    """Return a finite positive temperature, or None if invalid."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    temp = float(value)
    return temp if math.isfinite(temp) and temp > 0 else None


def rescale(probs: Sequence[float], temperature: float) -> list[float]:
    """Rescale probabilities with a fitted temperature."""
    temp = _valid_temperature(temperature)
    if temp is None:
        raise ValueError(f"temperature must be a finite positive number, got {temperature!r}")
    logs = [math.log(max(prob, EPS)) / temp for prob in probs]
    top = max(logs)
    weights = [math.exp(value - top) for value in logs]
    total = sum(weights)
    return [weight / total for weight in weights]


def temperature_for(calibration: Mapping[str, object] | None, kind: str, language: str) -> float:
    """Find a temperature by type and language, type, then global default."""
    if calibration is None:
        return 1.0
    temperatures = calibration.get("temperatures")
    if not isinstance(temperatures, Mapping):
        return 1.0
    for key in (f"{kind}:{language}", kind, "default"):
        temp = _valid_temperature(temperatures.get(key))
        if temp is not None:
            return temp
    return 1.0


def load_calibration(reference: str | Path | None) -> dict[str, object] | None:
    """Load a built-in calibration name or a JSON file path."""
    if reference is None:
        return None
    if isinstance(reference, str) and reference.startswith("builtin:"):
        name = reference.removeprefix("builtin:")
        if name not in {"deem-4b", "karar-4b", "wahler-4b"}:
            raise ValueError(f"unknown built-in calibration: {reference}")
        source = resources.files("localdive.decide").joinpath(f"calibration/{name}.json")
        with source.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    else:
        with Path(reference).open(encoding="utf-8") as handle:
            data = json.load(handle)
    if not isinstance(data, dict) or not isinstance(data.get("temperatures"), dict):
        raise ValueError("calibration must contain a temperatures object")
    for key, value in data["temperatures"].items():
        if _valid_temperature(value) is None:
            raise ValueError(f"calibration temperature {key!r} must be a finite positive number")
    return cast("dict[str, object]", data)
