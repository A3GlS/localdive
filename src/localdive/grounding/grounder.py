"""Ask a vision model where a control is."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from localdive.grounding.answer import point_from
from localdive.grounding.deixis import build_deixis_prompt, schema_for
from localdive.grounding.generic_json import SCHEMA, build_generic_prompt
from localdive.grounding.holo import build_holo_prompt
from localdive.grounding.uitars import build_uitars_prompt, parse_uitars
from localdive.interfaces import Brain, Point, Shot
from localdive.perception.screen import downscale
from localdive.perception.windows import Window
from localdive.providers.openai_compat import vision_message

ANSWER_TOKENS = 128
MAX_SIDE = 1920  # small controls get lost at 1280: 80 % hits instead of 88 % with deixis-4b
_COORDINATES = re.compile(
    r"[\s,]*(?:\b(?:located\s+)?(?:at|near|around)\s+)?(?:\b(?:coordinates?|position|point|pixels?)\s*:?\s*)?"
    r"(?:[(\[]\s*(?:x\s*[=:]\s*)?\d+(?:\.\d+)?\s*,\s*(?:y\s*[=:]\s*)?\d+(?:\.\d+)?"
    r"(?:\s*,\s*\d+(?:\.\d+)?){0,2}\s*[)\]]"
    r"|\bx\s*[=:]\s*\d+(?:\.\d+)?\s*,?\s*y\s*[=:]\s*\d+(?:\.\d+)?)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Adapter:
    """How one family of models is asked and how its answers are read."""

    prompt: Callable[[str], str]
    schema: dict[str, Any] | None = None
    read: Callable[[str, Shot, tuple[int, int]], Point] = point_from


ADAPTERS = {
    "deixis": Adapter(build_deixis_prompt, schema_for("click")),
    "holo": Adapter(build_holo_prompt, schema_for("click", refusal=False)),
    "uitars": Adapter(build_uitars_prompt, read=parse_uitars),
    "generic-json": Adapter(build_generic_prompt, SCHEMA),
}


def adapter_for(name: str) -> Adapter:
    try:
        return ADAPTERS[name]
    except KeyError as exc:
        raise ValueError(
            f"Unknown grounding adapter: {name}. Choose one of: {', '.join(ADAPTERS)}."
        ) from exc


def clean_target(target: str) -> str:
    """Drop coordinates that a language model guessed, they send the eyes to the wrong place."""
    return " ".join(_COORDINATES.sub("", target).split()).strip(" ,") or target


def close_up(shot: Shot, box: tuple[int, int, int, int]) -> Shot | None:
    """Cut a desktop box, in the units of the mouse, out of a screenshot."""
    left, top = (round(box[i] * shot.scale) - shot.origin[i] for i in (0, 1))
    right, bottom = left + round(box[2] * shot.scale), top + round(box[3] * shot.scale)
    left, top = max(0, left), max(0, top)
    right, bottom = min(shot.image.width, right), min(shot.image.height, bottom)
    if right - left < 32 or bottom - top < 32:
        return None
    origin = (shot.origin[0] + left, shot.origin[1] + top)
    return Shot(shot.image.crop((left, top, right, bottom)), shot.monitor, origin, shot.scale)


class VLMLocator:
    def __init__(self, brain: Brain, adapter: Adapter, max_side: int = MAX_SIDE) -> None:
        self.brain = brain
        self.adapter = adapter
        self.max_side = max_side

    def locate(self, shot: Shot, target: str, window: Window | None = None) -> Point:
        """Look at the whole screen, then closer at the window the user means."""
        target = clean_target(target)
        point = self._ask(shot, target)
        if not point.found and window is not None:
            view = close_up(shot, window.box)
            if view is not None:
                closer = self._ask(view, target)
                point = closer if closer.found else point
        return point

    def _ask(self, shot: Shot, target: str) -> Point:
        image, _ = downscale(shot.image, self.max_side)
        message = vision_message(self.adapter.prompt(target), image, image_first=True)
        reply = self.brain.step([message], [], schema=self.adapter.schema, max_tokens=ANSWER_TOKENS)
        return self.adapter.read(reply.content or "", shot, image.size)
