"""The registry entry must match the vendored schema and describe `localdive mcp` over stdio."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema

REGISTRY = Path(__file__).resolve().parents[2] / "integrations" / "mcp-registry"
SERVER = json.loads((REGISTRY / "server.json").read_text(encoding="utf-8"))
SCHEMA = json.loads((REGISTRY / "server.schema.json").read_text(encoding="utf-8"))


def test_server_json_matches_the_vendored_schema():
    jsonschema.Draft7Validator(SCHEMA).validate(SERVER)


def test_registry_name_matches_the_repository_owner():
    assert SERVER["name"] == "io.github.eschatialabs/localdive"
    assert SERVER["repository"] == {
        "url": "https://github.com/EschatiaLabs/localdive",
        "source": "github",
    }


def test_package_runs_the_mcp_server_over_stdio():
    assert len(SERVER["packages"]) == 1
    package = SERVER["packages"][0]
    assert package["registryType"] == "pypi"
    assert package["identifier"] == "localdive"
    assert package["version"] == SERVER["version"]
    assert package["runtimeHint"] == "uvx"
    assert package["packageArguments"] == [{"type": "positional", "value": "mcp"}]
    assert package["transport"] == {"type": "stdio"}
