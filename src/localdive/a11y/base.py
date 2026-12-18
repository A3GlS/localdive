"""What the accessibility sources share: roles, names, labels and the snapshot itself."""

from __future__ import annotations

import math
import re
import time
import unicodedata
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field, replace
from typing import Any

from localdive.a11y.types import Element, Snapshot
from localdive.perception.windows import Window, WindowSource, make_windows

Box = tuple[int, int, int, int]
ANYWHERE = (-(10**6), -(10**6), 2 * 10**6, 2 * 10**6)
_NO_WINDOW = "no window is open"
#: Without a name these say nothing. A field or a button can still be found by its place.
_NAMED_ONLY = {"text", "menuitem", "listitem", "treeitem"}
_UIA_TITLE_BAR = 50037
_TITLE_BAR_ROLES = {"titlebar", "controltypetitlebar"}
_TITLE_BAR_CLOSE = re.compile(
    r"^(?:"
    r"close(?: (?:window|button))?|close-button|window close"
    r"|schlie(?:ss|ß)en|cerrar|fermer|chiud(?:i|ere)|fechar|kapat|funga"
    r"|إغلاق|बंद करें|বন্ধ করুন|閉じる|닫기|关闭|關閉|[×✕✖]"
    r")$"
)

ATSPI_ROLES: dict[Any, str] = {
    "button": "button",
    "pushbutton": "button",
    "togglebutton": "button",
    "pushbuttonmenu": "button",
    "tablecolumnheader": "button",
    "switch": "switch",
    "hyperlink": "link",
    "link": "link",
    "menu": "menuitem",
    "menuitem": "menuitem",
    "checkmenuitem": "checkbox",
    "radiomenuitem": "radio",
    "menuitemradio": "radio",
    "menuitemcheckbox": "checkbox",
    "pagetab": "tab",
    "tab": "tab",
    "checkbox": "checkbox",
    "radiobutton": "radio",
    "radio": "radio",
    "entry": "textbox",
    "text": "textbox",
    "textbox": "textbox",
    "searchbox": "textbox",
    "autocomplete": "textbox",
    "dateeditor": "textbox",
    "terminal": "textbox",
    "documenttext": "textbox",
    "passwordtext": "textbox",
    "combobox": "combobox",
    "icon": "listitem",
    "listitem": "listitem",
    "tablecell": "listitem",
    "treeitem": "treeitem",
    "slider": "slider",
    "spinbutton": "slider",
    "label": "text",
    "static": "text",
    "heading": "text",
    "caption": "text",
    "statusbar": "text",
}

UIA_ROLES: dict[Any, str] = {
    50000: "button",
    50002: "checkbox",
    50003: "combobox",
    50004: "textbox",
    50005: "link",
    50007: "listitem",
    50011: "menuitem",
    50013: "radio",
    50014: "slider",
    50015: "slider",
    50016: "textbox",
    50019: "tab",
    50024: "treeitem",
    "button": "button",
    "controltypebutton": "button",
    "checkbox": "checkbox",
    "controltypecheckbox": "checkbox",
    "combobox": "combobox",
    "controltypecombobox": "combobox",
    "edit": "textbox",
    "controltypeedit": "textbox",
    "hyperlink": "link",
    "controltypehyperlink": "link",
    "listitem": "listitem",
    "controltypelistitem": "listitem",
    "menuitem": "menuitem",
    "controltypemenuitem": "menuitem",
    "radiobutton": "radio",
    "controltyperadiobutton": "radio",
    "scrollbar": "slider",
    "controltypescrollbar": "slider",
    "slider": "slider",
    "controltypeslider": "slider",
    "spinner": "textbox",
    "controltypespinner": "textbox",
    "switch": "switch",
    "controltypeswitch": "switch",
    "tabitem": "tab",
    "controltypetabitem": "tab",
    "treeitem": "treeitem",
    "controltypetreeitem": "treeitem",
}

AX_ROLES: dict[Any, str] = {
    "axbutton": "button",
    "axmenubutton": "button",
    "axlink": "link",
    "axmenuitem": "menuitem",
    "axtab": "tab",
    "axcheckbox": "checkbox",
    "axradiobutton": "radio",
    "axswitch": "switch",
    "axtextfield": "textbox",
    "axsecuretextfield": "textbox",
    "axtextarea": "textbox",
    "axcombobox": "combobox",
    "axpopupbutton": "combobox",
    "axlistitem": "listitem",
    "axrow": "listitem",
    "axoutlinerow": "treeitem",
    "axslider": "slider",
}


def clean_name(value: object) -> str:
    """Return a single-line name capped at the contract's 120 characters."""
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()[:120]


def normalize_role(role: object, table: dict[Any, str], subrole: object = None) -> str:
    """Map a backend role or subrole to a contract role."""
    for candidate in (subrole, role):
        if candidate is None:
            continue
        try:
            mapped = table.get(candidate)
        except TypeError:
            mapped = None
        if mapped is not None:
            return mapped
        key = re.sub(r"[^a-z0-9]+", "", str(candidate).lower())
        if key in table:
            return table[key]
    return "other"


def is_title_bar_role(role: object, subrole: object = None) -> bool:
    """Tell whether an accessibility node is a window's title bar."""
    for candidate in (subrole, role):
        if candidate is None:
            continue
        if candidate == _UIA_TITLE_BAR:
            return True
        if re.sub(r"[^a-z0-9]+", "", str(candidate).lower()) in _TITLE_BAR_ROLES:
            return True
    return False


def _fold_label(text: str) -> str:
    # Mirrors localdive.agent.targets.fold; kept inline to avoid a circular import.
    plain = []
    for char in text:
        base = "i" if char in "ıİ" else char
        if base < "\u0250" or "\u1e00" <= base < "\u1f00":
            base = unicodedata.normalize("NFD", base)[0]
        plain.append((base.lower() or base)[0])
    return " ".join("".join(plain).split())


def is_title_bar_close(role: str, name: str) -> bool:
    """Tell whether a button inside a title bar is the window's close control."""
    return role == "button" and bool(_TITLE_BAR_CLOSE.match(_fold_label(name)))


@dataclass(eq=False)
class Node:
    """One object of an accessibility tree. area is the part of the screen where it can show."""

    element: Element = Element(0, "other", "", None, (0, 0, 0, 0))
    area: Box = ANYWHERE
    #: A piece of the text of its parent.
    piece: bool = False
    #: Whether this node sits inside the window's title bar.
    in_title_bar: bool = False
    children: list[Any] = field(default_factory=list)

    def texts(self) -> Iterator[str]:
        """Yield the texts inside, which name a button or a row that has no name itself."""
        for child in self.children:
            if child.element.role == "text":
                yield child.element.name
            else:
                yield from child.texts()


def clip(box: Box, area: Box) -> Box:
    """Return the part of box inside area. Its width or height is 0 when there is none."""
    left, top = max(box[0], area[0]), max(box[1], area[1])
    right = min(box[0] + box[2], area[0] + area[2])
    bottom = min(box[1] + box[3], area[1] + area[3])
    return left, top, max(0, right - left), max(0, bottom - top)


def flatten(node: Node, owner: Element | None = None) -> Iterator[Element]:
    """Yield what a tree holds in the order of the app, each thing once."""
    element = node.element
    if element.role != "other" or element.focused:
        element = _seen(_named(element, node), node.area)
        if (
            node.in_title_bar
            and not element.closes_window
            and is_title_bar_close(element.role, element.name)
        ):
            element = replace(element, closes_window=True)
        if owner is None or not _repeats(element, owner, node.piece):
            yield element
            if element.role not in {"other", "tab"}:
                owner = element
    for child in node.children:
        yield from flatten(child, owner)


def _named(element: Element, node: Node) -> Element:
    if element.name or element.role in {"textbox", "combobox", "slider", "other"}:
        return element
    texts = list(dict.fromkeys(filter(None, node.texts())))
    if texts and element.role in {"listitem", "treeitem"}:
        # The first column of a row is what people call it.
        rest = clean_name(" ".join(texts[1:]))
        return replace(element, name=texts[0], description=element.description or rest)
    return replace(element, name=clean_name(" ".join(texts)) or element.description)


def _seen(element: Element, area: Box) -> Element:
    """Cut the box of a control to the part that can be clicked, or mark it as out of sight."""
    seen = clip(element.box, area)
    if not element.visible or any(seen[side] < min(4, element.box[side]) for side in (2, 3)):
        return replace(element, visible=False)
    return replace(element, box=seen)


def _repeats(element: Element, owner: Element, piece: bool) -> bool:
    """Tell whether something belongs to the control around it: its text, or the same once more."""
    if element.role == "text":
        return owner.role != "text" or piece
    return element.name == owner.name and math.dist(element.center, owner.center) < 8


def name_fields(elements: list[Element]) -> list[Element]:
    """Name fields that have no name by the text beside or above them, as a person would."""
    return [
        replace(element, name=_label(element, elements))
        if element.role in {"textbox", "combobox", "slider"} and not element.name
        else element
        for element in elements
    ]


def _label(field: Element, elements: list[Element]) -> str:
    x, y, width, height = field.box
    beside, above = [], []
    for other in elements:
        left, top, wide, high = other.box
        if other is field or not other.visible:
            continue
        if abs(top + high / 2 - y - height / 2) < max(height, high) / 2:
            beside.append((x - left - wide, other))
        elif left < x + width and left + wide > x:
            above.append((y - top - high, other))
    # With another control in between, the text belongs to that one. A sentence is no label.
    for near, furthest in ((beside, 100), (above, 30)):
        gap, other = min((pair for pair in near if pair[0] >= -5), default=(0, field), key=_gap)
        if other.role == "text" and gap <= furthest and len(other.name) <= 40:
            return other.name.rstrip(" :*")
    return ""


def _gap(pair: tuple[int, Element]) -> int:
    return pair[0]


def arrange(elements: Iterable[Element], limit: int) -> tuple[list[Element], str]:
    """Number what the user sees, in the order of the app, then what is out of sight."""
    kept = name_fields(
        [
            element
            for element in elements
            if element.box[2] > 0
            and element.box[3] > 0
            and (element.role != "other" or element.focused)
            and (element.name or element.role not in _NAMED_ONLY and element.visible)
        ]
    )
    visible = [
        element
        for element in kept
        if element.visible and (element.role == "text" or element.enabled)
    ]
    disabled = [
        element
        for element in kept
        if element.role != "text" and element.visible and not element.enabled
    ]
    hidden = [element for element in kept if element.role != "text" and not element.visible]
    ordered = [*visible, *disabled, *hidden]
    note = f"the first {limit} of {len(ordered)} elements" if len(ordered) > limit else ""
    return [
        replace(element, id=number) for number, element in enumerate(ordered[:limit])
    ], note


class TreeSource:
    """Reads the controls of one window from the accessibility tree of the platform."""

    name = ""

    def __init__(
        self,
        windows: WindowSource | None = None,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._windows = windows or make_windows()
        self._clock = clock

    def read(self, window: Window, deadline: float) -> tuple[list[Element], str]:
        """Return controls and texts in reading order and what went wrong."""
        raise NotImplementedError

    def snapshot(
        self,
        max_elements: int = 200,
        timeout_s: float = 1.5,
        window: Window | None = None,
    ) -> Snapshot:
        window = window or self._windows.target()
        if window is None:
            # Where windows cannot be listed at all, the source says why.
            return Snapshot("", "", (), self.name, getattr(self._windows, "note", _NO_WINDOW))
        try:
            found, note = self.read(window, self._clock() + timeout_s)
            elements, cut = arrange(found, max_elements)
        except Exception as exc:
            elements, note, cut = [], f"The controls of this window cannot be read: {exc}", ""
        return Snapshot(
            app=window.app,
            window=clean_name(window.title),
            elements=tuple(elements),
            source=self.name,
            note=note or cut or ("" if elements else "no controls found"),
        )


def map_box(
    box: tuple[float, float, float, float],
    origin: tuple[int, int] = (0, 0),
    scale: float = 1.0,
) -> tuple[int, int, int, int]:
    """Map monitor-local physical pixels to global actuator coordinates."""
    if scale <= 0:
        raise ValueError("scale must be positive")
    x, y, width, height = box
    origin_x, origin_y = origin
    return (
        round((origin_x + x) / scale),
        round((origin_y + y) / scale),
        round(width / scale),
        round(height / scale),
    )


def keep_element(
    role: str,
    box: tuple[int, int, int, int],
    *,
    enabled: bool,
    focused: bool,
    on_screen: bool = True,
    offscreen: bool = False,
    showing: bool = True,
    visible: bool = True,
) -> bool:
    """Apply the shared visibility, state, size, and role filters."""
    return (
        on_screen
        and not offscreen
        and showing
        and visible
        and (enabled or focused)
        and (role != "other" or focused)
        and box[2] > 0
        and box[3] > 0
    )


class TraversalBudget:
    """Bound both visited nodes and wall-clock time for one snapshot."""

    def __init__(
        self,
        max_elements: int,
        timeout_s: float,
        clock: Callable[[], float],
        deadline: float | None = None,
    ) -> None:
        self.max_nodes = max(0, max_elements)
        self.deadline = clock() + timeout_s if deadline is None else deadline
        self._clock = clock
        self.visited = 0
        self.note = ""

    def visit(self) -> bool:
        if self.visited >= self.max_nodes:
            self.note = f"stopped at the {self.max_nodes}-node budget"
            return False
        if self._clock() >= self.deadline:
            self.note = "snapshot timed out"
            return False
        self.visited += 1
        return True


class NullSource:
    """An empty source that explains why accessibility is unavailable."""

    def __init__(self, note: str) -> None:
        self.note = note

    def snapshot(
        self,
        max_elements: int = 200,
        timeout_s: float = 1.5,
        window: Window | None = None,
    ) -> Snapshot:
        return Snapshot(app="", window="", elements=(), source="none", note=self.note)
