import json
import os
import subprocess
import sys

import pytest
from PySide6.QtCore import Qt

from localdive.overlay import strings


def test_every_overlay_locale_has_every_string() -> None:
    expected_locales = {
        "en",
        "ar",
        "bn",
        "de",
        "es",
        "fr",
        "hi",
        "it",
        "ja",
        "ko",
        "pt-BR",
        "sw",
        "tr",
        "zh-CN",
    }

    assert set(strings.UI_STRINGS) == expected_locales
    assert all(set(values) == strings.STRING_KEYS for values in strings.UI_STRINGS.values())
    assert all(value.strip() for values in strings.UI_STRINGS.values() for value in values.values())
    assert strings.MIC_LABELS["en"] == "Mic"
    assert strings.MIC_LABELS["bn"] == "মাইক"


def test_mic_label_matches_the_locale_then_its_language_then_english() -> None:
    assert strings.mic_label("pt-BR") == "Microfone"
    assert strings.mic_label("de_AT") == "Mikrofon"
    assert strings.mic_label("pt") == "Microfone"
    assert strings.mic_label("zh") == strings.MIC_LABELS["zh-CN"]
    assert strings.mic_label("zh") != "Mic"


@pytest.mark.parametrize(
    ("system_name", "expected"),
    [
        ("tr_TR.UTF-8", "tr"),
        ("pt_BR", "pt-BR"),
        ("zh_CN", "zh-CN"),
        ("de_AT", "de"),
        ("ar_SA", "ar"),
        ("fr_CA", "fr"),
        ("pt", "pt-BR"),
        ("zh", "zh-CN"),
        ("PT", "pt-BR"),
        ("pt_PT", "en"),
        ("zh_TW", "en"),
        ("nl_NL", "en"),
        ("C", "en"),
    ],
)
def test_system_locale_names_resolve_to_a_shipped_locale(
    system_name: str, expected: str
) -> None:
    assert strings.resolve_locale(system_name) == expected


def test_overlay_layout_direction_follows_the_resolved_locale() -> None:
    assert strings.layout_direction("ar_SA") is Qt.LayoutDirection.RightToLeft
    assert strings.layout_direction("en_US") is Qt.LayoutDirection.LeftToRight
    assert strings.layout_direction("de_DE") is Qt.LayoutDirection.LeftToRight


@pytest.mark.skipif(sys.platform != "linux", reason="LANG drives QLocale.system on Linux")
def test_linux_lang_localizes_the_bar_reply_card_and_tray() -> None:
    code = """
import json
from PySide6.QtWidgets import QApplication
from localdive.overlay.app import FakeSession, OverlayApp
from localdive.overlay.pill import Pill
from localdive.overlay.pointer import PointerOverlay

qapp = QApplication([])
pill = Pill()
overlay = OverlayApp(FakeSession(), pill=pill, pointer=PointerOverlay(screens=[]))
pill.begin_response("r1", "act")
print(json.dumps({
    "locale": overlay.locale,
    "status": pill._status_label.text(),
    "placeholder": pill._field.placeholderText(),
    "route": pill.reply._route.text(),
    "reply_accessible": pill.reply.accessibleName(),
    "tray": overlay.tray.show_action.text(),
}, ensure_ascii=False))
overlay.close()
"""
    environment = os.environ.copy()
    environment["LANG"] = "tr_TR.UTF-8"
    environment["QT_QPA_PLATFORM"] = "offscreen"
    for name in ("LC_ALL", "LC_MESSAGES", "LANGUAGE"):
        environment.pop(name, None)

    result = subprocess.run(
        [sys.executable, "-c", code],
        check=True,
        capture_output=True,
        text=True,
        env=environment,
    )

    assert json.loads(result.stdout) == {
        "locale": "tr",
        "status": "Düşünüyor",
        "placeholder": "Bir istek yazın",
        "route": "Eylem",
        "reply_accessible": "localdive yanıtı. Son konuşmaları açın",
        "tray": "Çubuğu göster",
    }
