"""Windows accessibility elements from UI Automation."""

from __future__ import annotations

import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from localdive.a11y.base import (
    UIA_ROLES,
    TraversalBudget,
    clean_name,
    clip,
    keep_element,
    normalize_role,
)
from localdive.a11y.types import Element, Snapshot
from localdive.perception.windows import Window, WindowSource, make_windows

_CHECKED_ROLES = {"checkbox", "radio", "switch"}
_VALUE_ROLES = {"combobox", "slider", "textbox"}
_CACHE_PROPERTIES = (
    "UIA_NamePropertyId",
    "UIA_ControlTypePropertyId",
    "UIA_LocalizedControlTypePropertyId",
    "UIA_BoundingRectanglePropertyId",
    "UIA_IsEnabledPropertyId",
    "UIA_HasKeyboardFocusPropertyId",
    "UIA_IsOffscreenPropertyId",
    "UIA_ValueValuePropertyId",
    "UIA_ToggleToggleStatePropertyId",
    "UIA_SelectionItemIsSelectedPropertyId",
)


def _load_uia() -> tuple[Any, Any]:
    sys.coinit_flags = 0  # type: ignore[attr-defined]  # comtypes reads it when it is imported
    import comtypes
    from comtypes import client

    comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
    definitions = client.GetModule("UIAutomationCore.dll")
    automation = client.CreateObject(
        definitions.CUIAutomation8, interface=definitions.IUIAutomation2
    )
    # A program that hangs may hold up one call, never the whole snapshot.
    automation.ConnectionTimeout = automation.TransactionTimeout = 1000
    return automation, definitions


class UiaSource:
    """Read a window's cached UI Automation control view."""

    def __init__(
        self,
        windows: WindowSource | None = None,
        *,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._windows = windows or make_windows()
        self._clock = clock or time.monotonic
        # UI Automation must not be called from a thread that owns windows, so it gets its own.
        self._worker = ThreadPoolExecutor(1, "uia")
        self._automation, self._definitions = self._worker.submit(_load_uia).result()

    def snapshot(
        self,
        max_elements: int = 200,
        timeout_s: float = 1.5,
        window: Window | None = None,
    ) -> Snapshot:
        window = window or self._windows.target()
        if window is None:
            return Snapshot(app="", window="", elements=(), source="uia", note="no window is open")
        try:
            elements, note = self._worker.submit(
                self._read, window, TraversalBudget(max_elements, timeout_s, self._clock)
            ).result()
        except Exception as exc:
            elements, note = [], f"UI Automation snapshot failed: {exc}"
        if not elements and not note:
            note = "no actionable elements"
        return Snapshot(
            app=window.app,
            window=clean_name(window.title),
            elements=tuple(elements),
            source="uia",
            note=note,
        )

    def _read(self, window: Window, budget: TraversalBudget) -> tuple[list[Element], str]:
        cache = self._cache_request()
        root = self._automation.ElementFromHandleBuildCache(window.id, cache)
        return self._walk(root, cache, budget, window.box)

    def _cache_request(self) -> Any:
        cache = self._automation.CreateCacheRequest()
        for name in _CACHE_PROPERTIES:
            cache.AddProperty(getattr(self._definitions, name))
        return cache

    def _walk(
        self,
        root: Any,
        cache: Any,
        budget: TraversalBudget,
        area: tuple[int, int, int, int],
    ) -> tuple[list[Element], str]:
        elements: list[Element] = []
        stack = [(root, area)]
        partial = False
        while stack:
            node, area = stack.pop()
            if not budget.visit():
                break
            try:
                box = self._box(node)
            except Exception:
                partial = True
                continue
            inside = clip(box, area) if box[2] > 0 and box[3] > 0 else area
            try:
                children = self._children(node, cache)
            except Exception:
                children = []
                partial = True
            stack.extend((child, inside) for child in reversed(children))
            try:
                element = self._element(node, len(elements), box, area)
            except Exception:
                partial = True
                continue
            if element is not None:
                elements.append(element)
        note = budget.note or ("some accessibility nodes could not be read" if partial else "")
        return elements, note

    def _children(self, node: Any, cache: Any) -> list[Any]:
        result = node.FindAllBuildCache(
            self._definitions.TreeScope_Children,
            self._automation.ControlViewCondition,
            cache,
        )
        return [result.GetElement(index) for index in range(result.Length)]

    @staticmethod
    def _box(node: Any) -> tuple[int, int, int, int]:
        rectangle = node.CachedBoundingRectangle
        return (
            rectangle.left,
            rectangle.top,
            rectangle.right - rectangle.left,
            rectangle.bottom - rectangle.top,
        )

    def _element(
        self,
        node: Any,
        element_id: int,
        box: tuple[int, int, int, int],
        area: tuple[int, int, int, int],
    ) -> Element | None:
        role = normalize_role(
            node.CachedControlType,
            UIA_ROLES,
            getattr(node, "CachedLocalizedControlType", None),
        )
        enabled = bool(node.CachedIsEnabled)
        focused = bool(node.CachedHasKeyboardFocus)
        offscreen = bool(node.CachedIsOffscreen)
        seen = clip(box, area)
        visible = not offscreen and seen[2] >= min(4, box[2]) and seen[3] >= min(4, box[3])
        if not keep_element(
            role,
            box,
            enabled=True,
            focused=focused,
        ):
            return None
        return Element(
            id=element_id,
            role=role,
            name=clean_name(node.CachedName),
            value=self._value(node, role),
            box=box,
            enabled=enabled,
            focused=focused,
            checked=self._checked(node, role),
            visible=visible,
        )

    def _property(self, node: Any, name: str) -> Any | None:
        try:
            return node.GetCachedPropertyValue(getattr(self._definitions, name))
        except Exception:
            return None

    def _value(self, node: Any, role: str) -> str | None:
        if role not in _VALUE_ROLES:
            return None
        value = self._property(node, "UIA_ValueValuePropertyId")
        return None if value is None else str(value)

    def _checked(self, node: Any, role: str) -> bool | None:
        if role not in _CHECKED_ROLES:
            return None
        state = self._property(node, "UIA_ToggleToggleStatePropertyId")
        if state in {0, 1}:
            return bool(state)
        selected = self._property(node, "UIA_SelectionItemIsSelectedPropertyId")
        if selected in {False, True}:
            return bool(selected)
        return None
