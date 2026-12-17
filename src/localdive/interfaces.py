from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal, Protocol

import numpy as np
from PIL import Image

if TYPE_CHECKING:
    from localdive.perception.windows import Window


@dataclass
class Shot:
    image: Image.Image
    monitor: int
    origin: tuple[int, int]
    scale: float


@dataclass
class Point:
    """A place on the desktop in the units the mouse uses. box is x, y, width, height."""

    x: int
    y: int
    found: bool = True
    box: tuple[int, int, int, int] | None = None
    note: str = ""


@dataclass
class BrainReply:
    content: str | None = None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


class ModelError(RuntimeError):
    """A model call failed. kind lets callers react, fix tells the user what to do."""

    def __init__(
        self,
        message: str,
        kind: Literal[
            "unreachable", "missing", "timeout", "unsupported", "invalid", "error"
        ] = "error",
        fix: str = "",
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.fix = fix


class Screen(Protocol):
    def capture(self, monitor: int | None = None) -> Shot: ...


class Grounder(Protocol):
    def locate(self, shot: Shot, target: str, window: "Window | None" = None) -> Point:
        """Find target on the screen. A control that is hard to see is looked for in window."""
        ...


class Brain(Protocol):
    def step(
        self,
        messages: list[dict],
        tools: list[dict],
        *,
        schema: dict[str, Any] | None = None,
        max_tokens: int | None = None,
    ) -> BrainReply:
        """Answer once, without hidden reasoning. schema forces the content to be matching JSON."""
        ...


class Actuator(Protocol):
    def move(self, x: int, y: int, glide: float = 0.0) -> None: ...

    def click(self, x: int, y: int, button: str = "left", double: bool = False) -> None: ...

    def double_click(self, x: int, y: int, button: str = "left") -> None: ...

    def right_click(self, x: int, y: int) -> None: ...

    def drag(self, start: tuple[int, int], end: tuple[int, int]) -> None: ...

    def type_text(self, text: str) -> None: ...

    def press_keys(self, keys: list[str]) -> None: ...

    def scroll(
        self,
        direction: str,
        amount: int = 5,
        x: int | None = None,
        y: int | None = None,
    ) -> None: ...


class STT(Protocol):
    def transcribe(self, audio: np.ndarray, sample_rate: int) -> str: ...


class TTS(Protocol):
    def speak(self, text: str) -> None: ...

    def stop(self) -> None: ...


class Overlay(Protocol):
    def show_point(self, point: Point, label: str = "") -> None: ...

    def glide_to(self, point: Point) -> None:
        """Glide the ghost cursor to the point. Returns when it arrives, at the latest after a
        short bound, so the action at the point starts after the ghost."""
        ...

    def show_box(self, box: tuple[int, int, int, int], label: str = "") -> None: ...

    def clear(self) -> None: ...

    def set_status(self, status: str) -> None: ...

    def ask_confirm(self, prompt: str) -> bool: ...
