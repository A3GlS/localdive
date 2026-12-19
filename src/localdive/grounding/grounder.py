"""Ask a vision model where a control is."""

import math
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from PIL import Image

from localdive.grounding.answer import point_from
from localdive.grounding.deixis import build_deixis_prompt, schema_for
from localdive.grounding.generic_json import SCHEMA, build_generic_prompt
from localdive.grounding.holo import build_holo_prompt
from localdive.grounding.os_atlas import build_os_atlas_prompt, parse_os_atlas
from localdive.grounding.qwen25_vl import build_qwen25_vl_prompt, parse_qwen25_vl
from localdive.grounding.uitars import build_uitars_prompt, parse_uitars
from localdive.interfaces import Brain, Point, Shot
from localdive.perception.windows import Window
from localdive.providers.openai_compat import vision_message

ANSWER_TOKENS = 128
MAX_SIDE = 1920  # small controls get lost at 1280, and Ollama sends the models no more than this
MIN_PIXELS = 1000 * 32 * 32  # smaller pictures are enlarged, the models miss controls in them
MAX_ENLARGE = 3.0
# These sit outside of every window, so the window is the wrong place to start.
_OUTSIDE = re.compile(
    r"\b(dock|menu ?bar|menu|task ?bar|system tray|start button|desktop|spotlight)\b", re.IGNORECASE
)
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
    picture_apart: bool = False  # the picture in a message of its own, before the question


ADAPTERS = {
    "deixis": Adapter(build_deixis_prompt, schema_for("click")),
    # Ollama puts a picture behind the text of its message. This model then finds half as much.
    "deixis-0.8b": Adapter(build_deixis_prompt, schema_for("click"), picture_apart=True),
    "holo": Adapter(build_holo_prompt, schema_for("click", refusal=False)),
    "uitars": Adapter(build_uitars_prompt, read=parse_uitars),
    "qwen2.5-vl": Adapter(build_qwen25_vl_prompt, read=parse_qwen25_vl),
    "os-atlas": Adapter(build_os_atlas_prompt, read=parse_os_atlas),
    "generic-json": Adapter(build_generic_prompt, SCHEMA),
}


def adapter_for(name: str, model: str = "") -> Adapter:
    if name == "deixis" and "deixis-0.8b" in model.lower():
        name = "deixis-0.8b"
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

    def locate(
        self,
        shot: Shot,
        target: str,
        window: Window | None = None,
        *,
        focus: tuple[int, int, int, int] | None = None,
    ) -> Point:
        """Look closely at a recent dirty region or target window, then the whole screen."""
        target = clean_target(target)
        looks = [shot]
        view = close_up(shot, window.box) if window is not None else None
        outside = bool(_OUTSIDE.search(target))
        if view is not None and _area(view) < 0.8 * _area(shot):
            looks.insert(1 if outside else 0, view)
        if focus is not None and not outside:
            dirty = close_up(shot, focus)
            if (
                dirty is not None
                and dirty.image.width >= 64
                and dirty.image.height >= 64
                and _area(dirty) < 0.5 * _area(shot)
                and (view is None or _area(dirty) < 0.75 * _area(view))
            ):
                looks.insert(0, dirty)
        for look in looks:
            point = self._ask(look, target)
            if point.found:
                break
        return point

    def _ask(self, shot: Shot, target: str) -> Point:
        image = self._fit(shot.image)
        prompt = self.adapter.prompt(target)
        message = vision_message(prompt, image, image_first=True)
        messages = [message]
        if self.adapter.picture_apart:
            picture = {"role": "user", "content": message["content"][:1]}
            messages = [picture, {"role": "user", "content": prompt}]
        reply = self.brain.step(messages, [], schema=self.adapter.schema, max_tokens=ANSWER_TOKENS)
        return self.adapter.read(reply.content or "", shot, image.size)

    def _fit(self, image: Image.Image) -> Image.Image:
        enlarge = min(MAX_ENLARGE, math.sqrt(MIN_PIXELS / (image.width * image.height)))
        factor = min(max(1.0, enlarge), self.max_side / max(image.size))
        size = (max(1, round(image.width * factor)), max(1, round(image.height * factor)))
        return image.resize(size, Image.Resampling.LANCZOS)


def _area(shot: Shot) -> int:
    return shot.image.width * shot.image.height
