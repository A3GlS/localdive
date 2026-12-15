"""Fixtures shared by the integrations tests.

The plugin is loaded under its own module name so the folder can be named anything, and a fake
``localdive.api`` is installed so no real screen, microphone or model is touched.
"""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
INTEGRATIONS = TESTS_DIR.parent
PLUGIN_DIR = INTEGRATIONS / "hermes"
PLUGIN_MODULE = "hermes_localdive_plugin"

API_FUNCTIONS = (
    "screenshot",
    "locate",
    "click",
    "type_text",
    "press_keys",
    "scroll",
    "open",
    "point",
    "say",
    "listen",
    "run_task",
    "status",
)


class FakeCtx:
    """The slice of the Hermes plugin context this plugin uses."""

    def __init__(self) -> None:
        self.tools: dict[str, dict] = {}

    def register_tool(self, name, toolset, schema, handler, **kwargs):
        self.tools[name] = {"toolset": toolset, "schema": schema, "handler": handler}

    def get_config(self, key, default=None):
        return default


@pytest.fixture(scope="session")
def plugin():
    if PLUGIN_MODULE in sys.modules:
        return sys.modules[PLUGIN_MODULE]
    spec = importlib.util.spec_from_file_location(
        PLUGIN_MODULE, PLUGIN_DIR / "__init__.py", submodule_search_locations=[str(PLUGIN_DIR)])
    module = importlib.util.module_from_spec(spec)
    sys.modules[PLUGIN_MODULE] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def fake_api(monkeypatch):
    """A fake localdive package. Calls are recorded as (function name, keyword arguments)."""
    calls: list[tuple[str, dict]] = []
    api = types.ModuleType("localdive.api")

    def make(name: str):
        def record(*args, **kwargs):
            calls.append((name, kwargs))
            return {"called": name, "kwargs": kwargs}

        return record

    for name in API_FUNCTIONS:
        setattr(api, name, make(name))
    package = types.ModuleType("localdive")
    package.__path__ = []  # a package, so `from localdive import api` resolves to the fake
    package.api = api
    monkeypatch.setitem(sys.modules, "localdive", package)
    monkeypatch.setitem(sys.modules, "localdive.api", api)
    return calls
