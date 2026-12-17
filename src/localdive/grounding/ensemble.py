"""Combine two vision grounders (for example, local Deixis + remote VLM) for higher accuracy."""

from __future__ import annotations

import json
import math
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from typing import Any, Literal

from PIL import Image, ImageDraw

from localdive.grounding.grounder import VLMLocator
from localdive.interfaces import Brain, Grounder, ModelError, Point, Shot
from localdive.perception.windows import Window
from localdive.providers.openai_compat import vision_message

DEFAULT_AGREE_PX = 64.0
_REFEREE_MAX_SIDE = 1280
_ARBITRATE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"choice": {"type": "string", "enum": ["A", "B", "neither"]}},
    "required": ["choice"],
}


def _annotate_candidates(shot: Shot, first: Point, second: Point) -> Image.Image:
    """Draw clearly labeled A (red) and B (blue) target markers on a copy of the screenshot."""
    image = shot.image.convert("RGB")
    scale_x = 1.0
    scale_y = 1.0
    longest = max(image.size)
    if longest > _REFEREE_MAX_SIDE:
        factor = _REFEREE_MAX_SIDE / longest
        new_size = (max(1, round(image.width * factor)), max(1, round(image.height * factor)))
        scale_x = new_size[0] / image.width
        scale_y = new_size[1] / image.height
        image = image.resize(new_size, Image.Resampling.LANCZOS)

    draw = ImageDraw.Draw(image)
    radius = 16
    for label, point, color in (("A", first, (220, 38, 38)), ("B", second, (37, 99, 235))):
        px = round((round(point.x * shot.scale) - shot.origin[0]) * scale_x)
        py = round((round(point.y * shot.scale) - shot.origin[1]) * scale_y)
        px = max(radius, min(image.width - radius - 1, px))
        py = max(radius, min(image.height - radius - 1, py))
        draw.ellipse((px - radius, py - radius, px + radius, py + radius), outline=color, width=3)
        badge = (px + radius - 2, py - radius - 2, px + radius + 16, py - radius + 14)
        draw.rectangle(badge, fill=color)
        draw.text((px + radius + 3, py - radius), label, fill=(255, 255, 255))
    return image


class EnsembleGrounder:
    """Pair a primary grounder with an advisor model in fallback or parallel cross-check mode."""

    def __init__(
        self,
        primary: Grounder,
        advisor: Grounder,
        *,
        mode: Literal["fallback", "parallel"] = "fallback",
        agree_px: float = DEFAULT_AGREE_PX,
        referee: Brain | None = None,
    ) -> None:
        if mode not in {"fallback", "parallel"}:
            raise ValueError(f"Unknown advisor mode {mode!r}. Choose 'fallback' or 'parallel'.")
        if agree_px < 0:
            raise ValueError("agree_px must be non-negative.")
        self.primary = primary
        self.advisor = advisor
        self.mode = mode
        self.agree_px = float(agree_px)
        self.referee = referee

    def locate(
        self,
        shot: Shot,
        target: str,
        window: Window | None = None,
        *,
        focus: tuple[int, int, int, int] | None = None,
    ) -> Point:
        if self.mode == "fallback":
            return self._locate_fallback(shot, target, window, focus)
        return self._locate_parallel(shot, target, window, focus)

    def _call(
        self,
        grounder: Grounder,
        shot: Shot,
        target: str,
        window: Window | None,
        focus: tuple[int, int, int, int] | None,
    ) -> Point:
        if focus is not None and isinstance(grounder, (VLMLocator, EnsembleGrounder)):
            return grounder.locate(shot, target, window, focus=focus)
        return grounder.locate(shot, target, window)

    def _safe_call(
        self,
        grounder: Grounder,
        shot: Shot,
        target: str,
        window: Window | None,
        focus: tuple[int, int, int, int] | None,
    ) -> tuple[Point | None, ModelError | None]:
        try:
            return self._call(grounder, shot, target, window, focus), None
        except ModelError as exc:
            return None, exc

    def _locate_fallback(
        self,
        shot: Shot,
        target: str,
        window: Window | None,
        focus: tuple[int, int, int, int] | None,
    ) -> Point:
        primary_point, primary_error = self._safe_call(self.primary, shot, target, window, focus)
        if primary_point is not None and primary_point.found:
            return primary_point
        advisor_point, advisor_error = self._safe_call(self.advisor, shot, target, window, focus)
        if advisor_point is not None and advisor_point.found:
            return advisor_point
        if primary_point is not None:
            return primary_point
        if advisor_point is not None:
            return advisor_point
        assert primary_error is not None or advisor_error is not None
        raise primary_error or advisor_error  # type: ignore[misc]

    def _locate_parallel(
        self,
        shot: Shot,
        target: str,
        window: Window | None,
        focus: tuple[int, int, int, int] | None,
    ) -> Point:
        with ThreadPoolExecutor(max_workers=2) as pool:
            fut_primary = pool.submit(self._safe_call, self.primary, shot, target, window, focus)
            fut_advisor = pool.submit(self._safe_call, self.advisor, shot, target, window, focus)
            primary_point, primary_error = fut_primary.result()
            advisor_point, advisor_error = fut_advisor.result()

        p_found = primary_point is not None and primary_point.found
        a_found = advisor_point is not None and advisor_point.found

        if p_found and not a_found:
            assert primary_point is not None
            return primary_point
        if a_found and not p_found:
            assert advisor_point is not None
            return advisor_point
        if not p_found and not a_found:
            if primary_point is not None:
                return primary_point
            if advisor_point is not None:
                return advisor_point
            raise primary_error or advisor_error  # type: ignore[misc]

        assert primary_point is not None and advisor_point is not None
        distance = math.hypot(primary_point.x - advisor_point.x, primary_point.y - advisor_point.y)
        if distance <= self.agree_px:
            return primary_point
        return self._arbitrate(shot, target, primary_point, advisor_point)

    def _arbitrate(self, shot: Shot, target: str, primary: Point, advisor: Point) -> Point:
        referee = self.referee
        if referee is None or not getattr(referee, "vision", False):
            return advisor
        annotated = _annotate_candidates(shot, primary, advisor)
        prompt = (
            f'Two models proposed different click targets for "{target}": '
            "red circle A and blue circle B. "
            'Reply with JSON: {"choice": "A"}, {"choice": "B"}, or {"choice": "neither"} '
            "if neither marker sits on the intended control."
        )
        message = vision_message(prompt, annotated, image_first=True)
        try:
            reply = referee.step([message], [], schema=_ARBITRATE_SCHEMA, max_tokens=24)
        except ModelError:
            return advisor
        choice: str | None = None
        with suppress(ValueError, AttributeError, TypeError):
            parsed = json.loads(reply.content or "{}")
            if isinstance(parsed, dict):
                choice = parsed.get("choice")
        if choice == "A":
            return primary
        if choice == "B":
            return advisor
        if choice == "neither":
            return Point(0, 0, found=False, note="Vision models disagreed on the target.")
        return advisor
