import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from localdive.overlay.confirm import ConfirmCard, ask_confirm, spoken_answer


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("yes", True),
        ("Yes please", True),
        ("okay", True),
        ("allow it", True),
        ("no", False),
        ("Nope", False),
        ("cancel that", False),
        ("don't", False),
        ("what time is it", None),
        ("", None),
    ],
)
def test_spoken_answer(text: str, expected: bool | None) -> None:
    assert spoken_answer(text) is expected


def test_card_builds_with_the_prompt(qapp) -> None:
    card = ConfirmCard("Send the message?", timeout=5.0)

    assert card.prompt == "Send the message?"
    assert card._label.text() == "Send the message?"
    assert card._allow.text() == "Allow (Enter)"
    assert card._deny.text() == "Deny (Esc)"
    assert card.resolved is False

    card.deleteLater()


def test_enter_allows_and_escape_denies(qapp, pump) -> None:
    allowed = ConfirmCard("Send?", timeout=5.0)
    results: list[bool] = []
    allowed.finished.connect(results.append)
    allowed.show_card()
    QTest.keyClick(allowed, Qt.Key.Key_Return)
    assert allowed.result is True
    assert results == [True]

    denied = ConfirmCard("Delete?", timeout=5.0)
    denied.finished.connect(results.append)
    denied.show_card()
    QTest.keyClick(denied, Qt.Key.Key_Escape)
    assert denied.result is False
    assert results == [True, False]


def test_buttons_allow_and_deny(qapp) -> None:
    card = ConfirmCard("Send?", timeout=5.0)
    card.show_card()

    QTest.mouseClick(card._allow, Qt.MouseButton.LeftButton)
    assert card.result is True

    card = ConfirmCard("Send?", timeout=5.0)
    card.show_card()
    QTest.mouseClick(card._deny, Qt.MouseButton.LeftButton)
    assert card.result is False


def test_a_timeout_denies(qapp, pump) -> None:
    card = ConfirmCard("Send?", timeout=0.2)
    results: list[bool] = []
    card.finished.connect(results.append)
    card.show_card()

    pump(0.5)

    assert card.resolved is True
    assert card.result is False
    assert results == [False]


def test_answers_resolve_only_for_yes_or_no(qapp) -> None:
    card = ConfirmCard("Send?", timeout=5.0)
    card.show_card()

    assert card.answer("what is this") is False
    assert card.resolved is False
    assert card.answer("yes") is True
    assert card.result is True
    assert card.answer("no") is True  # recognised, but the first answer stands
    assert card.result is True


def test_closing_the_card_denies(qapp) -> None:
    card = ConfirmCard("Send?", timeout=5.0)
    card.show_card()

    card.close()

    assert card.result is False


def test_card_paints_glass_and_the_timeout_bar(qapp, pump) -> None:
    card = ConfirmCard("Send the message?", timeout=5.0)
    card.show_card()
    pump(0.2)

    image = card.grab().toImage()

    assert image.pixelColor(card.width() // 2, 20).alpha() > 0  # glass
    assert image.pixelColor(card.width() // 2, card.height() - 24).alpha() > 0  # bar


def test_ask_confirm_allows_from_the_nested_loop(qapp) -> None:
    def allow() -> None:
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, ConfirmCard):
                widget.allow()

    QTimer.singleShot(100, allow)

    assert ask_confirm("Send the message?", timeout=5.0) is True


def test_ask_confirm_denies_after_the_timeout(qapp) -> None:
    assert ask_confirm("Send the message?", timeout=0.2) is False
