"""Use localdive the way other programs and the bar do. run.py starts this file as its own process.

Usage: python drivers.py config|api|mcp|bar JSON
The last line of output is one JSON object with the answer. The bar writes events to a file instead.
"""

import asyncio
import json
import sys
import threading
import time
from pathlib import Path
from typing import Any


def write_config(wish: dict[str, Any]) -> None:
    """Save the preset with the wanted changes as the user's configuration."""
    from localdive.config import profile_config, save_config

    config = profile_config(wish["preset"])
    for key, value in wish["changes"].items():
        if isinstance(value, dict) and isinstance(config.get(key), dict):
            config[key].update(value)
        else:
            config[key] = value
    print(json.dumps({"path": str(save_config(config)), "config": config}, default=str))


def through_api(wish: dict[str, Any]) -> None:
    from localdive import api
    from localdive.config import load_config

    api.configure(load_config())
    if wish["call"]:
        name, arguments = wish["call"]
        result = getattr(api, name)(**arguments)
    else:
        result = api.run_task(wish["say"], mode=wish["mode"])
    print(json.dumps(result, default=str))


def through_mcp(wish: dict[str, Any]) -> None:
    """Start the real server on stdio and call it like an MCP client."""
    from mcp import ClientSession, StdioServerParameters, types
    from mcp.client.stdio import stdio_client

    asked: list[str] = []

    async def answer(context: Any, request: Any) -> types.ElicitResult:
        asked.append(request.message)
        if wish["approve"]:
            return types.ElicitResult(action="accept", content={"approved": True})
        return types.ElicitResult(action="decline")

    async def call() -> dict[str, Any]:
        import os

        server = StdioServerParameters(
            command=sys.executable, args=["-m", "localdive", "mcp"], env=dict(os.environ)
        )
        async with (
            stdio_client(server) as (read, write),
            ClientSession(read, write, elicitation_callback=answer) as session,
        ):
            await session.initialize()
            if wish["call"]:
                name, arguments = wish["call"]
            else:
                name, arguments = "run_task", {"goal": wish["say"], "mode": wish["mode"]}
            result = await session.call_tool(name, arguments)
            texts = [part.text for part in result.content if hasattr(part, "text")]
            try:
                return dict(json.loads(texts[0]))
            except (IndexError, ValueError):
                return {"ok": False, "error": " ".join(texts) or "empty reply"}

    print(json.dumps({**asyncio.run(call()), "asked": len(asked)}))


def through_bar(wish: dict[str, Any]) -> None:
    """Run the real `localdive up` and note its session events, the input focus and its buttons."""
    from PySide6.QtCore import QObject, QTimer
    from PySide6.QtWidgets import (
        QAbstractButton,
        QApplication,
        QLineEdit,
        QPlainTextEdit,
        QTextEdit,
    )

    from localdive.overlay import app as overlay_app
    from localdive.session import duplex

    log = Path(wish["events"])
    lock = threading.Lock()
    started = time.monotonic()

    def note(kind: str, **data: Any) -> None:
        with lock, log.open("a", encoding="utf-8") as stream:
            row = {"at": round(time.monotonic() - started, 2), "type": kind, "data": data}
            stream.write(json.dumps(row, default=str) + "\n")

    create = duplex.create_local_session

    def create_and_listen(*args: Any, **kwargs: Any) -> Any:
        session = create(*args, **kwargs)
        events = session.bus.subscribe()

        def follow() -> None:
            while True:
                event = events.get()
                if event.type != "input_audio.level":
                    note(event.type, **event.data)

        threading.Thread(target=follow, daemon=True).start()
        return session

    duplex.create_local_session = create_and_listen

    class Watch(QObject):
        def __init__(self) -> None:
            super().__init__()
            self.focused: bool | None = None
            self.buttons: list[Any] = []
            self.timer = QTimer(self)
            self.timer.timeout.connect(self.look)
            self.timer.start(100)

        def look(self) -> None:
            widget = QApplication.focusWidget()
            focused = isinstance(widget, QLineEdit | QTextEdit | QPlainTextEdit)
            if focused != self.focused:
                self.focused = focused
                note("bar.focus", focused=focused)
            buttons = []
            for button in QApplication.allWidgets():
                if isinstance(button, QAbstractButton) and button.isVisible() and button.text():
                    scale = 1.0 if sys.platform == "darwin" else button.devicePixelRatioF()
                    middle = button.mapToGlobal(button.rect().center())
                    origin = button.screen().geometry().topLeft()
                    place = origin + (middle - origin) * scale
                    buttons.append([button.text(), place.x(), place.y()])
            if buttons != self.buttons:
                self.buttons = buttons
                note("bar.buttons", buttons=buttons)

    start = overlay_app.OverlayApp.start

    def start_and_watch(self: Any) -> None:
        start(self)
        self._desktop_test_watch = Watch()
        note("bar.started")

    overlay_app.OverlayApp.start = start_and_watch

    from localdive.cli import app

    app(["up", "--listen", "off", "--no-voice"])


if __name__ == "__main__":
    driver = {
        "config": write_config,
        "api": through_api,
        "mcp": through_mcp,
        "bar": through_bar,
    }[sys.argv[1]]
    driver(json.loads(sys.argv[2]))
