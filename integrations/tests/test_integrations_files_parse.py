"""Every JSON, YAML and TOML file under integrations/ must load, and no file may hide a character.

PyYAML is used when it is importable; otherwise the strict subset loader in _miniyaml.py parses the
YAML files. The subset loader has its own cases below so a bug in it fails loudly.
"""

from __future__ import annotations

import json
from pathlib import Path

import _miniyaml
import pytest
import tomllib
from _yamlload import load_yaml

INTEGRATIONS = Path(__file__).resolve().parent.parent
DOCS = INTEGRATIONS.parent / "docs" / "integrations"
SKIP_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache"}
INVISIBLE = {chr(code) for code in (
    0x200B, 0x200C, 0x200D, 0x2060, 0x2062, 0x2063, 0x2064, 0xFEFF,
    0x202A, 0x202B, 0x202C, 0x202D, 0x202E, 0x2066, 0x2067, 0x2068, 0x2069)}
EM_DASH = "\u2014"


def files(suffixes: set[str]):
    found = []
    for path in sorted(INTEGRATIONS.rglob("*")):
        if path.is_file() and path.suffix.lower() in suffixes and not SKIP_DIRS & set(path.parts):
            found.append(path)
    return found


def test_the_expected_files_exist():
    suffix_set = {".json", ".yaml", ".yml", ".toml"}
    relative = {path.relative_to(INTEGRATIONS).as_posix() for path in files(suffix_set)}
    assert {
        "hermes/plugin.yaml",
        "hermes/plugin-catalog-localdive.yaml",
        "hermes/pyproject.toml",
        "mcp-clients/claude-desktop.json",
        "mcp-clients/codex.toml",
        "mcp-clients/continue.yaml",
        "mcp-clients/cursor.json",
        "mcp-clients/goose.yaml",
        "mcp-clients/hermes-agent.yaml",
        "mcp-clients/lm-studio.json",
        "mcp-clients/opencode.json",
        "mcp-clients/vscode.json",
        "mcp-clients/windsurf.json",
        "mcp-clients/zed.json",
        "mcp-registry/server.json",
        "mcp-registry/server.schema.json",
    } <= relative


def test_every_json_file_parses():
    for path in files({".json"}):
        with path.open(encoding="utf-8") as handle:
            assert json.load(handle) is not None, path


def test_every_toml_file_parses():
    for path in files({".toml"}):
        with path.open("rb") as handle:
            assert tomllib.load(handle) is not None, path


def test_every_yaml_file_parses():
    for path in files({".yaml", ".yml"}):
        loaded = load_yaml(path.read_text(encoding="utf-8"))
        assert isinstance(loaded, dict) and loaded, path


def bad_characters(root: Path, skip_names: frozenset[str] = frozenset()) -> list[str]:
    found = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.name in skip_names or SKIP_DIRS & set(path.parts):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        relative = path.relative_to(root)
        for number, line in enumerate(text.splitlines(), start=1):
            for char in sorted(INVISIBLE & set(line)):
                found.append(f"{relative}:{number} U+{ord(char):04X}")
            if EM_DASH in line:
                found.append(f"{relative}:{number} em dash")
    return found


def test_no_invisible_characters_and_no_em_dashes():
    assert bad_characters(INTEGRATIONS) == []


def test_docs_contain_no_invisible_characters_and_no_em_dashes():
    assert bad_characters(DOCS, frozenset({"hermes-validate.txt"})) == []


def test_the_preset_files_exist():
    assert {path.name for path in (INTEGRATIONS / "presets").glob("*.md")} == {
        "hermes.md",
        "claude-desktop.md",
        "ollama.md",
        "lm-studio.md",
        "llama-cpp.md",
        "mlx.md",
    }


def test_mini_loader_reads_the_subset():
    document = _miniyaml.loads(
        "# comment\n"
        "name: localdive\n"
        'version: "0.1.0"\n'
        "requires: '>=0.23.0'\n"
        "enabled: true\n"
        "count: 3\n"
        "ratio: 0.5\n"
        "empty:\n"
        "tags: [computer-use, voice]\n"
        "nothing: []\n"
        "settings: {}\n"
        "tools:\n"
        "  - one\n"
        "  - two\n"
        "nested:\n"
        "  key: value\n"
    )
    assert document == {
        "name": "localdive",
        "version": "0.1.0",
        "requires": ">=0.23.0",
        "enabled": True,
        "count": 3,
        "ratio": 0.5,
        "empty": None,
        "tags": ["computer-use", "voice"],
        "nothing": [],
        "settings": {},
        "tools": ["one", "two"],
        "nested": {"key": "value"},
    }


def test_mini_loader_reads_sequences_of_mappings():
    document = _miniyaml.loads(
        "mcpServers:\n"
        "  - name: localdive\n"
        "    command: uvx\n"
        "    args:\n"
        "      - localdive\n"
        "      - mcp\n"
    )
    assert document == {"mcpServers": [
        {"name": "localdive", "command": "uvx", "args": ["localdive", "mcp"]}]}


@pytest.mark.parametrize("text", [
    "a: 1\na: 2\n",             # duplicate key
    "a:\n\tb: 1\n",             # tab indentation
    "a: 1\n  b: 2\n",           # indented line after a scalar
    "a: foo: bar\n",            # plain scalar with ': '
    "a: [1, 2\n",               # unterminated inline list
    "a: 'x\n",                  # unterminated quoted string
])
def test_mini_loader_rejects_unsupported_yaml(text):
    with pytest.raises(_miniyaml.MiniYamlError):
        _miniyaml.loads(text)
