"""Types shared by the accessibility sources and the agent loop."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from localdive.perception.windows import Window

ROLES = (
    "button",
    "link",
    "menuitem",
    "tab",
    "checkbox",
    "radio",
    "switch",
    "textbox",
    "combobox",
    "listitem",
    "treeitem",
    "slider",
    "text",
    "other",
)


@dataclass(frozen=True)
class Element:
    """One control, or a plain text. box is x, y, width, height in the units the mouse uses.

    visible is False for a control that has to be scrolled into view first.
    closes_window is True for a window's own close button in the title bar.
    """

    id: int
    role: str
    name: str
    value: str | None
    box: tuple[int, int, int, int]
    enabled: bool = True
    focused: bool = False
    checked: bool | None = None
    selected: bool | None = None
    expanded: bool | None = None
    description: str = ""
    window: str = ""
    visible: bool = True
    closes_window: bool = False

    @property
    def center(self) -> tuple[int, int]:
        x, y, w, h = self.box
        return x + w // 2, y + h // 2


@dataclass(frozen=True)
class Snapshot:
    app: str
    window: str
    elements: tuple[Element, ...]
    source: str
    note: str = ""


class ElementSource(Protocol):
    def snapshot(
        self,
        max_elements: int = 200,
        timeout_s: float = 1.5,
        window: Window | None = None,
    ) -> Snapshot:
        """Read window, or the window the user means when it is None."""
        ...
