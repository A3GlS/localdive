"""Registration against a Hermes-like context, without Hermes installed."""

from __future__ import annotations

import json

from conftest import FakeCtx


def test_register_wires_every_tool(plugin):
    ctx = FakeCtx()
    plugin.register(ctx)
    assert set(ctx.tools) == set(plugin.schemas.SCHEMAS)
    assert len(ctx.tools) == 12
    for name, entry in ctx.tools.items():
        assert entry["toolset"] == "localdive"
        assert entry["schema"]["name"] == name
        assert entry["schema"]["parameters"]["type"] == "object"
        assert len(entry["schema"]["description"]) > 60
        assert callable(entry["handler"])


def test_register_needs_no_optional_context_surface(plugin):
    class MinimalCtx:
        def __init__(self):
            self.tools = {}

        def register_tool(self, name, **kwargs):
            self.tools[name] = kwargs

    ctx = MinimalCtx()
    plugin.register(ctx)
    assert len(ctx.tools) == 12


def test_every_handler_returns_json_text(plugin, fake_api):
    for name, handler in plugin.tools.HANDLERS.items():
        payload = json.loads(handler({}))
        assert isinstance(payload, dict) and "ok" in payload, name
