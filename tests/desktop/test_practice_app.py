"""The practice app must show what a person would see, and stay silent where nothing happens."""

from pathlib import Path
from xml.etree import ElementTree

import pytest
from practice_app import NEWS, news
from PySide6.QtSvg import QSvgRenderer


@pytest.mark.parametrize(
    ("event", "lang", "line"),
    [
        ("send", "en", "Message sent"),
        ("archive:35", "en", "Archive 35 opened"),
        ("menu:Share:Notes.md", "en", "Share:Notes.md chosen"),
        ("delete", "tr", "Örnek dosyalar silindi"),
        ("open_file:Report.txt", "de", "Report.txt geöffnet"),
        ("photo:open", "en", "Selected: open"),
        ("photo:north", "tr", "Seçildi: north"),
        ("photo:fresh", "de", "Ausgewählt: fresh"),
    ],
)
def test_buttons_without_another_effect_show_a_line(event: str, lang: str, line: str) -> None:
    assert news(event, lang) == line


@pytest.mark.parametrize("event", ["open:settings", "dark:True", "refresh", "sync"])
def test_everything_else_shows_nothing(event: str) -> None:
    assert news(event, "en") == ""


def test_every_language_has_every_line() -> None:
    assert NEWS["tr"].keys() == NEWS["de"].keys() == NEWS["en"].keys()


@pytest.mark.parametrize("asset", ["landscape.svg", "map.svg", "market.svg"])
def test_picture_assets_are_local_apache_licensed_and_renderable(asset: str) -> None:
    path = Path(__file__).with_name("assets") / asset
    source = path.read_text(encoding="utf-8")
    root = ElementTree.fromstring(source)

    assert "SPDX-License-Identifier: Apache-2.0" in source
    assert root.tag.endswith("svg")
    assert any(element.tag.endswith("text") for element in root.iter())
    assert QSvgRenderer(str(path)).isValid()
    assert not [
        value
        for element in root.iter()
        for key, value in element.attrib.items()
        if key.endswith("href") and not value.startswith("#")
    ]
