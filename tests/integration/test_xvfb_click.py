import json
import os
import sys
import time

import pytest
from PIL import Image

from localdive.actions.input import PynputActuator
from localdive.agent.loop import AgentLoop
from localdive.interfaces import BrainReply, Point, Shot
from localdive.perception.screen import WindowInfo

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        sys.platform != "linux" or not os.environ.get("DISPLAY"),
        reason="requires an X11 display",
    ),
]


class FakeScreen:
    def capture(self, monitor: int | None = None) -> Shot:
        return Shot(Image.new("RGB", (300, 200), "white"), 1, (0, 0), 1.0)


class ScriptedBrain:
    def __init__(self) -> None:
        self.replies = iter(
            [
                {
                    "name": "click",
                    "arguments": {"target": "OK"},
                },
                {
                    "name": "done",
                    "arguments": {"summary": "Clicked OK"},
                },
            ]
        )

    def step(self, messages: list[dict], tools: list[dict]) -> BrainReply:
        call = next(self.replies)
        return BrainReply(
            tool_calls=[
                {
                    "function": {
                        "name": call["name"],
                        "arguments": json.dumps(call["arguments"]),
                    }
                }
            ]
        )


class ScriptedGrounder:
    def __init__(self, centre: tuple[int, int]) -> None:
        self.centre = centre

    def locate(self, shot: Shot, target: str) -> Point:
        assert target == "OK"
        return Point(*self.centre)


def test_real_pynput_click_fires_ok_button() -> None:
    tkinter = pytest.importorskip("tkinter")
    root = tkinter.Tk()
    fired: list[str] = []
    try:
        root.title("localdive integration")
        root.geometry("300x200+100+100")
        root.attributes("-topmost", True)
        frame = tkinter.Frame(root)
        frame.pack(expand=True)
        for label in ("Cancel", "OK", "Help"):
            tkinter.Button(
                frame,
                text=label,
                width=8,
                command=lambda name=label: fired.append(name),
            ).pack(side="left", padx=4)
        root.update_idletasks()
        root.update()
        root.focus_force()
        root.update()
        ok_button = frame.winfo_children()[1]
        centre = (
            ok_button.winfo_rootx() + ok_button.winfo_width() // 2,
            ok_button.winfo_rooty() + ok_button.winfo_height() // 2,
        )

        loop = AgentLoop(
            ScriptedBrain(),
            FakeScreen(),
            ScriptedGrounder(centre),
            PynputActuator(),
            vision=False,
            window_info=lambda: WindowInfo(title="localdive integration", app="Tk"),
        )
        result = loop.run("Click OK")

        deadline = time.monotonic() + 3
        while not fired and time.monotonic() < deadline:
            root.update()
            time.sleep(0.01)
        root.update()

        assert result.ok
        assert fired == ["OK"]
    finally:
        root.destroy()
