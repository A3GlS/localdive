import sys
from pathlib import Path

from typer.testing import CliRunner

import localdive
from localdive.cli import app

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib


def test_import() -> None:
    assert localdive.__version__ == "0.1.0"


def test_cli_help() -> None:
    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "open source alternative" in result.stdout


def test_cli_version_option() -> None:
    result = CliRunner().invoke(app, ["--version"])
    assert result.exit_code == 0
    assert result.stdout.strip() == f"localdive {localdive.__version__}"


def test_every_command_has_one_line_help() -> None:
    commands = [
        (["up", "--help"], "Start the overlay"),
        (["do", "--help"], "Carry out a task"),
        (["run", "--help"], "Route a request"),
        (["point", "--help"], "Point at a screen element"),
        (["mcp", "--help"], "Run the MCP server"),
        (["setup", "--help"], "Recommend a profile"),
        (["doctor", "--help"], "Use every part of localdive"),
        (["models", "list", "--help"], "List available profiles"),
        (["models", "pull", "--help"], "Install, select and check"),
        (["config", "path", "--help"], "Print the configuration file path"),
        (["config", "show", "--help"], "Print the effective configuration"),
        (["config", "edit", "--help"], "Open the configuration file"),
        (["version", "--help"], "Print the localdive version"),
    ]
    runner = CliRunner()
    for arguments, help_text in commands:
        result = runner.invoke(app, arguments)
        assert result.exit_code == 0, arguments
        assert help_text in result.stdout, arguments


def test_dependency_markers_and_extras() -> None:
    path = Path(__file__).parents[1] / "pyproject.toml"
    project = tomllib.loads(path.read_text(encoding="utf-8"))["project"]
    dependencies = project["dependencies"]
    extras = project["optional-dependencies"]

    for dependency in dependencies:
        if dependency.startswith("pyobjc-"):
            assert "sys_platform == 'darwin'" in dependency
        if dependency.startswith("comtypes"):
            assert "sys_platform == 'win32'" in dependency
    # Newer releases have no wheel for Intel Macs, and compiling them fails without OpenSSL.
    intel = "sys_platform == 'darwin' and platform_machine == 'x86_64'"
    assert f"cryptography<49; {intel}" in dependencies
    for extra in ("voice", "ui", "macos", "windows"):
        assert set(extras[extra]) <= set(extras["all"])
    assert set(extras["voice"]) == {"sherpa-onnx>=2.0.4", "sounddevice>=0.5"}
    assert set(extras["ui"]) == {"PySide6>=6.7"}
