"""Read the legal answers from the first token's probabilities."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence


def answer_logits(symbols: Sequence[str], table: Mapping[str, float]) -> list[float] | None:
    """Return logits for the legal symbols, None when the model wants to say something else."""
    found: dict[str, float] = {}
    for token, value in table.items():
        symbol = token.strip()
        found[symbol] = max(value, found.get(symbol, value))
    if not any(symbol in found for symbol in symbols):
        return None
    missing = min(table.values()) - 1.0
    return [found.get(symbol, missing) for symbol in symbols]


def softmax(logits: Sequence[float]) -> list[float]:
    """Normalize legal answer logits without admitting any other token."""
    top = max(logits)
    weights = [math.exp(logit - top) for logit in logits]
    total = sum(weights)
    return [weight / total for weight in weights]
