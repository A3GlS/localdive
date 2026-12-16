import importlib.util
from pathlib import Path

import pytest

_PATH = Path(__file__).parents[1] / "scripts" / "check_docs.py"
_SPEC = importlib.util.spec_from_file_location("check_docs", _PATH)
assert _SPEC is not None and _SPEC.loader is not None
check_docs = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check_docs)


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
