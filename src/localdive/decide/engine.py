"""Decision engine: one constrained answer per field, on every runtime."""

from __future__ import annotations

import json
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any, Literal, cast

import httpx
from PIL import Image

from localdive.providers import OllamaBrain, OpenAICompatBrain, make_brain, vision_message

from .calibrate import load_calibration, rescale, temperature_for
from .prompt import (
    DECISION_TOKEN,
    CompiledField,
    CompiledPrompt,
    Language,
    chat_messages,
    compile_request,
    render_prompt,
)
from .readout import answer_logits, softmax
from .types import UNKNOWN, Decider, Decision, FieldResult, Question

MAX_OPTIONS = 20


class JevDecider:
    """Decide each field from the probabilities of the first answer token.

    Models trained on the Jev format get it as a raw ChatML prompt. Every other model gets a chat
    message in its own template. A server without token probabilities is asked for a schema answer.
    """

    def __init__(
        self,
        client: OllamaBrain | OpenAICompatBrain,
        *,
        prompt: Literal["chat", "jev"] = "chat",
        calibration: str | Path | None = None,
        language: Language = "en",
    ) -> None:
        self.client = client
        self.model = client.model
        self.prompt = prompt
        self.language = language
        self._calibration = load_calibration(calibration)
        self._probabilities = True

    def load(self) -> float:
        """Load the model ahead of the first decision. Returns the seconds it took."""
        return self.client.load()

    def decide(
        self,
        state: dict[str, object],
        questions: dict[str, Question],
        *,
        image: Image.Image | None = None,
    ) -> Decision:
        """Answer the questions in order. image is used when the model can see."""
        started = time.perf_counter()
        compiled = compile_request(state, questions, language=self.language)
        for field in compiled.fields:
            count = sum(value != UNKNOWN for value in field.values)
            if count > MAX_OPTIONS:
                raise ValueError(
                    f"question {field.name!r} has {count} options; "
                    f"the limit is {MAX_OPTIONS} options plus unknown"
                )
        seen = image if self.client.vision and self.prompt == "chat" else None
        results: dict[str, FieldResult] = {}
        for field in compiled.fields:
            probs = self._from_tokens(compiled, field, results, seen)
            if probs is None:
                probs = self._from_answers(field, seen)
            selected = max(range(len(probs)), key=probs.__getitem__)
            results[field.name] = FieldResult(
                value=field.values[selected],
                probs=dict(zip(field.values, probs, strict=True)),
                confidence=probs[selected],
            )
        return Decision(
            fields=results,
            model=self.model,
            latency_s=time.perf_counter() - started,
            calibrated=self._calibration is not None and self._probabilities,
        )

    def _from_tokens(
        self,
        compiled: CompiledPrompt,
        field: CompiledField,
        results: dict[str, FieldResult],
        image: Image.Image | None,
    ) -> list[float] | None:
        if not self._probabilities:
            return None
        if self.prompt == "jev":
            text = render_prompt(compiled)
            for done in compiled.fields[: len(results)]:
                symbol = done.symbols[done.values.index(results[done.name].value)]
                text = text.replace(DECISION_TOKEN, symbol, 1)
            table = self.client.first_token(text.partition(DECISION_TOKEN)[0])
        else:
            table = self.client.first_token(self._messages(field, image))
        if not table:
            self._probabilities = False
            return None
        logits = answer_logits(field.symbols, table)
        if logits is None:
            return None
        probs = softmax(logits)
        if self._calibration is not None:
            probs = rescale(probs, temperature_for(self._calibration, field.kind, self.language))
        return probs

    def _from_answers(self, field: CompiledField, image: Image.Image | None) -> list[float]:
        """Ask for a schema answer, again with the options reversed, and a third time on a tie.

        The share of equal answers is the only evidence, so two equal answers of five options give
        73 %, and answers that depend on the order of the options stay below 60 %.
        """
        votes: Counter[str] = Counter()
        schema = {
            "type": "object",
            "properties": {"answer": {"type": "string", "enum": field.symbols}},
            "required": ["answer"],
            "additionalProperties": False,
        }
        count = len(field.values)
        orders = [list(range(count)), list(range(count))[::-1]]
        rotated = orders[0][count // 2 :] + orders[0][: count // 2]
        if rotated not in orders:
            orders.append(rotated)
        for order in orders:
            if len(votes) == 1 and votes.total() == 2:
                break
            shuffled = replace(
                field,
                values=[field.values[index] for index in order],
                lines=[field.lines[index] for index in order],
            )
            reply = self.client.step(
                self._messages(shuffled, image), [], schema=schema, max_tokens=32
            )
            answer = json.loads(reply.content or "{}").get("answer")
            if answer in field.symbols:
                votes[shuffled.values[field.symbols.index(answer)]] += 1
        total = votes.total() + 1
        return [(votes[value] + 1 / count) / total for value in field.values]

    def _messages(self, field: CompiledField, image: Image.Image | None) -> list[dict[str, Any]]:
        system, user = chat_messages(field)
        if image is not None:
            return [system, vision_message(user["content"], image, image_first=True)]
        return [system, user]


def make_decider(
    settings: dict[str, Any],
    *,
    on_event: Callable[[dict[str, Any]], None] | None = None,
    transport: httpx.BaseTransport | None = None,
) -> Decider:
    """Build a decision engine from the shared configuration contract."""
    language = settings.get("language", "en")
    if language not in ("en", "tr", "de"):
        raise ValueError("language must be 'en', 'tr', or 'de'")
    prompt = settings.get("prompt", "chat")
    if prompt not in ("chat", "jev"):
        raise ValueError("prompt must be 'chat' or 'jev'")
    client = make_brain(
        {"timeout": settings.get("timeout_s", 60), "vision": False, **settings},
        role="decider",
        on_event=on_event,
        transport=transport,
    )
    return JevDecider(
        cast("OllamaBrain | OpenAICompatBrain", client),
        prompt=cast("Literal['chat', 'jev']", prompt),
        calibration=settings.get("calibration"),
        language=cast("Language", language),
    )
