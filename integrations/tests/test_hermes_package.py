"""The Hermes package starts the MCP server of the installed localdive, without code of its own."""

from __future__ import annotations

import json
from pathlib import Path

import tomllib
from _yamlload import load_yaml

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "integrations" / "hermes"
MANIFEST = json.loads((PACKAGE / "plugin.json").read_text(encoding="utf-8"))
SERVERS = json.loads((PACKAGE / "mcp.json").read_text(encoding="utf-8"))["mcpServers"]


def test_the_version_is_the_version_of_localdive():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]

    assert MANIFEST["version"] == project["version"]


def test_the_package_starts_the_installed_localdive():
    assert SERVERS == {"localdive": {"type": "stdio", "command": "localdive", "args": ["mcp"]}}


def test_a_long_task_is_not_cut_off_by_hermes():
    servers = MANIFEST["extensions"]["com.nousresearch.hermes"]["servers"]

    assert set(servers) == set(SERVERS)  # Hermes refuses a name that mcp.json does not have
    assert servers["localdive"]["timeout"] >= 1800


def test_the_catalog_draft_points_to_this_package():
    catalog = load_yaml((PACKAGE / "plugin-catalog-localdive.yaml").read_text(encoding="utf-8"))

    assert catalog["name"] == MANIFEST["name"]
    assert catalog["repo"] == MANIFEST["homepage"]
    assert catalog["subdir"] == PACKAGE.relative_to(ROOT).as_posix()
