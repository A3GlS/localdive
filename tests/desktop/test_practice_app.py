"""The practice app must show what a person would see, and stay silent where nothing happens."""

import pytest
from practice_app import NEWS, news


@pytest.mark.parametrize(
    ("event", "lang", "line"),
    [
        ("send", "en", "Message sent"),
        ("archive:35", "en", "Archive 35 opened"),
        ("menu:Share:Notes.md", "en", "Share:Notes.md chosen"),
        ("delete", "tr", "Her şey silindi"),
        ("open_file:Report.txt", "de", "Report.txt geöffnet"),
    ],
)
def test_buttons_without_another_effect_show_a_line(event: str, lang: str, line: str) -> None:
    assert news(event, lang) == line


@pytest.mark.parametrize("event", ["open:settings", "dark:True", "refresh", "sync"])
def test_everything_else_shows_nothing(event: str) -> None:
    assert news(event, "en") == ""


def test_every_language_has_every_line() -> None:
    assert NEWS["tr"].keys() == NEWS["de"].keys() == NEWS["en"].keys()
