import importlib.util
from pathlib import Path

import pytest
from typer.core import TyperGroup
from typer.main import get_command

from localdive.cli import app

_PATH = Path(__file__).parents[1] / "scripts" / "check_docs.py"
_SPEC = importlib.util.spec_from_file_location("check_docs", _PATH)
assert _SPEC is not None and _SPEC.loader is not None
check_docs = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check_docs)


def test_markdown_files_includes_translated_pages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(check_docs, "ROOT", tmp_path)
    translations = tmp_path / "docs" / "i18n"
    guide = translations / "de" / "install.md"
    guide.parent.mkdir(parents=True)
    guide.touch()
    readme = translations / "README.de.md"
    readme.touch()

    files = check_docs.markdown_files()

    assert files.count(readme) == 1
    assert files.count(guide) == 1


def test_a_package_requirement_is_not_a_command() -> None:
    requirement = "localdive @ git+https://github.com/EschatiaLabs/localdive"

    assert check_docs.parse_command(requirement, "page.md") is None


def test_an_unknown_command_is_still_reported() -> None:
    assert check_docs.parse_command("localdive models pull tiny", "page.md") == (
        ("models", "pull"),
        (),
        "page.md",
    )
    with pytest.raises(ValueError, match="unknown localdive command 'fly'"):
        check_docs.parse_command("localdive fly @ home", "page.md")


def test_command_lists_match_the_typer_app() -> None:
    cli = get_command(app)

    assert set(cli.commands) == check_docs.TOP_LEVEL
    assert {
        name: set(command.commands)
        for name, command in cli.commands.items()
        if isinstance(command, TyperGroup)
    } == check_docs.SUBCOMMANDS
