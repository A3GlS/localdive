"""localdive for Hermes Agent: see the screen, point, click, type, listen and talk."""

from __future__ import annotations

from . import schemas, tools


def register(ctx) -> None:
    for name, schema in schemas.SCHEMAS.items():
        ctx.register_tool(name=name, toolset="localdive", schema=schema,
                          handler=tools.HANDLERS[name])
