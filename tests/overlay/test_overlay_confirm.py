import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QStyle

from localdive.overlay.confirm import ConfirmCard, InlineConfirm, spoken_answer


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("yes", True),
        ("allow it", True),
        ("no", False),
        ("cancel that", False),
        ("what time is it", None),
    ],
)
def test_spoken_answer(text: str, expected: bool | None) -> None:
    assert spoken_answer(text) is expected


def test_inline_confirm_supports_arbitrary_options(qapp) -> None:
    widget = InlineConfirm("r1", "Choose a destination", ["Desktop", "Documents"])
    answers: list[tuple[str, str]] = []
    widget.answered.connect(lambda response_id, choice: answers.append((response_id, choice)))

    widget.buttons[1].click()

    assert answers == [("r1", "Documents")]


def test_inline_confirm_localizes_standard_options_and_keeps_canonical_values(qapp) -> None:
    widget = InlineConfirm("r1", "Gönderilsin mi?", ["Allow", "Deny"], locale="tr")
    answers: list[tuple[str, str]] = []
    widget.answered.connect(lambda response_id, choice: answers.append((response_id, choice)))

    assert [button.text() for button in widget.buttons] == ["İzin ver", "Reddet"]
    assert widget.accessibleName() == "Onay isteği"
    assert widget.buttons[0].accessibleName() == "İzin ver"
    widget.buttons[0].click()

    assert answers == [("r1", "Allow")]


def test_arabic_confirm_mirrors_prompt_and_standard_options(qapp) -> None:
    widget = InlineConfirm("r1", "هل تريد المتابعة؟", ["Allow", "Deny"], locale="ar")
    prompt = widget.findChild(QLabel, "confirmPrompt")

    assert widget.layoutDirection() is Qt.LayoutDirection.RightToLeft
    assert prompt is not None
    assert QStyle.visualAlignment(
        prompt.layoutDirection(), prompt.alignment()
    ) & Qt.AlignmentFlag.AlignRight
    assert [button.text() for button in widget.buttons] == ["السماح", "رفض"]


def test_inline_confirm_keyboard_defaults_to_first_and_last_option(qapp) -> None:
    allowed = InlineConfirm("r1", "Send?", ["Allow", "Deny"])
    answers: list[tuple[str, str]] = []
    allowed.answered.connect(lambda response_id, choice: answers.append((response_id, choice)))
    QTest.keyClick(allowed, Qt.Key.Key_Return)

    denied = InlineConfirm("r2", "Delete?", ["Allow", "Deny"])
    denied.answered.connect(lambda response_id, choice: answers.append((response_id, choice)))
    QTest.keyClick(denied, Qt.Key.Key_Escape)

    assert answers == [("r1", "Allow"), ("r2", "Deny")]


def test_standalone_confirm_keeps_allow_deny_and_timeout_behavior(qapp, pump) -> None:
    allowed = ConfirmCard("Send?", timeout=5.0)
    allowed.show_card()
    QTest.keyClick(allowed, Qt.Key.Key_Return)
    assert allowed.result is True

    timed_out = ConfirmCard("Send?", timeout=0.1)
    timed_out.show_card()
    pump(0.3)
    assert timed_out.result is False
