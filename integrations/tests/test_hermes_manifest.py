"""The manifest, the package metadata and the catalog draft must agree with the code."""

from __future__ import annotations

import re
from pathlib import Path

import tomllib
from _yamlload import load_yaml

INTEGRATIONS = Path(__file__).resolve().parent.parent
PLUGIN_DIR = INTEGRATIONS / "hermes"
MANIFEST = load_yaml((PLUGIN_DIR / "plugin.yaml").read_text(encoding="utf-8"))
CATALOG = load_yaml((PLUGIN_DIR / "plugin-catalog-localdive.yaml").read_text(encoding="utf-8"))
PROJECT = tomllib.loads((PLUGIN_DIR / "pyproject.toml").read_text(encoding="utf-8"))["project"]
TOOLS = [
    "localdive_screenshot",
    "localdive_locate",
    "localdive_click",
    "localdive_type",
    "localdive_keys",
    "localdive_scroll",
    "localdive_open",
    "localdive_point",
    "localdive_say",
    "localdive_listen",
    "localdive_run_task",
    "localdive_status",
]


def test_manifest_identity():
    assert MANIFEST["name"] == "localdive"
    assert MANIFEST["version"] == PROJECT["version"]
    assert MANIFEST["manifest_version"] == 2
    assert MANIFEST["api_version"] == 1
    assert MANIFEST["license"] == "Apache-2.0"
    assert MANIFEST["author"] == "Mert Kaya"
    assert MANIFEST["homepage"] == "https://github.com/EschatiaLabs/localdive"
    assert re.fullmatch(r">=\d+\.\d+\.\d+", MANIFEST["requires_hermes"])


def test_declared_tools_match_the_code(plugin):
    assert MANIFEST["provides_tools"] == TOOLS
    assert set(MANIFEST["provides_tools"]) == set(plugin.schemas.SCHEMAS)
    assert set(MANIFEST["provides_tools"]) == set(plugin.tools.HANDLERS)


def test_dependencies_are_identical_in_both_files():
    assert MANIFEST["python_dependencies"] == PROJECT["dependencies"]
    for dependency in MANIFEST["python_dependencies"]:
        assert re.search(r">=[\d.]+,<[\d.]+", dependency), dependency


def test_catalog_entry_is_a_faithful_draft():
    assert CATALOG["name"] == MANIFEST["name"]
    assert CATALOG["repo"] == MANIFEST["homepage"]
    assert CATALOG["subdir"] == "integrations/hermes"
    assert CATALOG["tier"] == "community"
    assert CATALOG["category"] in {"desktop", "memory", "platform", "web", "tools", "voice",
                                   "automation", "models", "general"}
    assert CATALOG["requires_hermes"] == MANIFEST["requires_hermes"]
    assert CATALOG["sha"] == "TODO" and CATALOG["version"] == "TODO"
    assert set(CATALOG["platforms"]) <= {"linux", "macos", "windows"}
    capabilities = CATALOG["capabilities"]
    assert capabilities["provides_tools"] == MANIFEST["provides_tools"]
    assert capabilities["provides_hooks"] == []
    assert capabilities["provides_middleware"] == []
    assert capabilities["requires_env"] == []


def test_readme_stays_plain_markdown():
    readme = (PLUGIN_DIR / "README.md").read_text(encoding="utf-8")
    for line in readme.splitlines():
        assert not line.lstrip().startswith("|"), line
    lowered = readme.lower()
    for tag in ("<table", "<img", "<div", "<br", "<p>", "<details"):
        assert tag not in lowered, tag
