"""macOS accessibility elements from ApplicationServices."""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from typing import Any

from localdive.a11y.base import (
    AX_ROLES,
    TraversalBudget,
    clean_name,
    clip,
    keep_element,
    map_box,
    normalize_role,
)
from localdive.a11y.types import Element, Snapshot
from localdive.perception.windows import Window, WindowSource, make_windows

_CHECKED_ROLES = {"checkbox", "radio", "switch"}
_VALUE_ROLES = {"combobox", "slider", "textbox"}
_PERMISSION_NOTE = (
    "Accessibility permission is required. Enable localdive in "
    "System Settings > Privacy & Security > Accessibility."
)


def _load_ax() -> Any:
    import ApplicationServices

    return ApplicationServices


def _window_id(element: Any) -> int:
    from localdive.perception.macos import window_id

    return window_id(element)


class AxSource:
    """Read the accessibility tree of one window."""

    def __init__(
        self,
        windows: WindowSource | None = None,
        *,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._services = _load_ax()
        self._windows = windows or make_windows()
        self._clock = clock or time.monotonic

    def snapshot(
        self,
        max_elements: int = 200,
        timeout_s: float = 1.5,
        window: Window | None = None,
    ) -> Snapshot:
        if not self._services.AXIsProcessTrusted():
            return Snapshot(app="", window="", elements=(), source="none", note=_PERMISSION_NOTE)
        window = window or self._windows.target()
        if window is None:
            return Snapshot(app="", window="", elements=(), source="ax", note="no window is open")
        try:
            budget = TraversalBudget(max_elements, timeout_s, self._clock)
            root = self._root(window)
            if root is None:
                elements, note = [], "the window has no accessibility information"
            else:
                elements, note = self._walk(root, budget, window.box)
        except Exception as exc:
            elements, note = [], f"Accessibility snapshot failed: {exc}"
        if not elements and not note:
            note = "no actionable elements"
        return Snapshot(
            app=window.app,
            window=clean_name(window.title),
            elements=tuple(elements),
            source="ax",
            note=note,
        )

    def _root(self, window: Window) -> Any:
        application = self._services.AXUIElementCreateApplication(window.pid)
        for element in self._attribute(application, "AXWindows") or []:
            if _window_id(element) == window.id:
                return element
        return self._attribute(application, "AXFocusedWindow")

    def _attribute(self, element: Any, name: str) -> Any:
        error, value = self._services.AXUIElementCopyAttributeValue(element, name, None)
        return value if error == 0 else None

    def _walk(
        self,
        window: Any,
        budget: TraversalBudget,
        area: tuple[int, int, int, int],
    ) -> tuple[list[Element], str]:
        elements: list[Element] = []
        stack = [(window, area)]
        partial = False
        while stack:
            node, area = stack.pop()
            if not budget.visit():
                break
            try:
                box = self._box(node)
            except Exception:
                box = None
                partial = True
            inside = clip(box, area) if box is not None else area
            children = self._attribute(node, "AXChildren") or []
            child_areas = self._child_areas(children, inside)
            stack.extend(
                (child, child_area)
                for child, child_area in reversed(list(zip(children, child_areas, strict=True)))
            )
            try:
                element = self._element(node, len(elements), box, area)
            except Exception:
                partial = True
                continue
            if element is not None:
                elements.append(element)
        note = budget.note or ("some accessibility nodes could not be read" if partial else "")
        return elements, note

    def _child_areas(
        self,
        children: list[Any],
        area: tuple[int, int, int, int],
    ) -> list[tuple[int, int, int, int]]:
        """Use a vertical scrollbar to find the viewport of its aligned sibling content."""
        boxes = []
        for child in children:
            try:
                boxes.append(self._box(child))
            except Exception:
                boxes.append(None)
        areas = [area] * len(children)
        for bar_index, (child, bar) in enumerate(zip(children, boxes, strict=True)):
            if (
                self._attribute(child, "AXRole") != "AXScrollBar"
                or bar is None
                or bar[3] <= bar[2]
            ):
                continue
            anchors = [
                box
                for index, box in enumerate(boxes)
                if index != bar_index
                and box is not None
                and box[0] + box[2] <= bar[0]
                and box[1] < bar[1] + bar[3]
                and bar[1] < box[1] + box[3]
            ]
            if not anchors:
                continue
            left = min(box[0] for box in anchors)
            right = max(box[0] + box[2] for box in anchors)
            viewport = clip(area, (area[0], bar[1], bar[0] + bar[2] - area[0], bar[3]))
            for index, box in enumerate(boxes):
                if (
                    box is not None
                    and box[0] < right
                    and left < box[0] + box[2]
                    and box[0] + box[2] <= bar[0]
                ):
                    areas[index] = viewport
        return areas

    def _box(self, node: Any) -> tuple[int, int, int, int] | None:
        position = self._value_ref(self._attribute(node, "AXPosition"), "kAXValueTypeCGPoint")
        size = self._value_ref(self._attribute(node, "AXSize"), "kAXValueTypeCGSize")
        return None if position is None or size is None else map_box((*position, *size))

    def _element(
        self,
        node: Any,
        element_id: int,
        box: tuple[int, int, int, int] | None,
        area: tuple[int, int, int, int],
    ) -> Element | None:
        subrole = self._attribute(node, "AXSubrole")
        role = normalize_role(
            self._attribute(node, "AXRole"),
            AX_ROLES,
            subrole,
        )
        enabled = bool(self._attribute(node, "AXEnabled"))
        focused = bool(self._attribute(node, "AXFocused"))
        if box is None:
            return None
        visible = self._attribute(node, "AXVisible")
        shown = not bool(self._attribute(node, "AXHidden"))
        shown = shown and (visible is None or bool(visible))
        seen = clip(box, area)
        shown = shown and seen[2] >= min(4, box[2]) and seen[3] >= min(4, box[3])
        if not keep_element(
            role,
            box,
            enabled=True,
            focused=focused,
        ):
            return None
        name = self._name(node)
        raw_value = self._attribute(node, "AXValue")
        value = str(raw_value) if role in _VALUE_ROLES and raw_value is not None else None
        checked = self._checked(raw_value) if role in _CHECKED_ROLES else None
        closes_window = role == "button" and clean_name(subrole) == "AXCloseButton"
        return Element(
            id=element_id,
            role=role,
            name=name,
            value=value,
            box=box,
            enabled=enabled,
            focused=focused,
            checked=checked,
            visible=shown,
            closes_window=closes_window,
        )

    def _name(self, node: Any) -> str:
        title = clean_name(self._attribute(node, "AXTitle"))
        title_element = self._attribute(node, "AXTitleUIElement")
        label = ""
        if title_element is not None:
            label = clean_name(
                self._attribute(title_element, "AXValue")
                or self._attribute(title_element, "AXTitle")
            )
        for value in (
            title,
            label,
            clean_name(self._attribute(node, "AXDescription")),
            clean_name(self._attribute(node, "AXHelp")),
            clean_name(self._attribute(node, "AXPlaceholderValue")),
        ):
            if value:
                return value
        subrole = clean_name(self._attribute(node, "AXSubrole"))
        words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", subrole.removeprefix("AX"))
        return words.lower()

    def _value_ref(self, value: Any, value_type: str) -> tuple[float, float] | None:
        if value is None:
            return None
        if not isinstance(value, tuple | list):
            result = self._services.AXValueGetValue(
                value, getattr(self._services, value_type), None
            )
            if not isinstance(result, tuple) or len(result) != 2 or not result[0]:
                return None
            value = result[1]
        first = getattr(value, "x", None)
        if first is not None:
            return float(first), float(value.y)
        first = getattr(value, "width", None)
        if first is not None:
            return float(first), float(value.height)
        return float(value[0]), float(value[1])

    @staticmethod
    def _checked(value: Any) -> bool | None:
        if value is None or value == 2:
            return None
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"0", "false", "off", "no"}:
                return False
            if normalized in {"1", "true", "on", "yes"}:
                return True
            return None
        return bool(value)
