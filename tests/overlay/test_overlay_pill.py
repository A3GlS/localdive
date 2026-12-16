import pytest
import shiboken6
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel

from localdive.overlay import strings, theme
from localdive.overlay.pill import (
    MIC_BARS_GAP,
    MIC_BARS_WIDTH,
    PILL_MAX_WIDTH,
    ActionState,
    Pill,
)


@pytest.fixture
def pill(qapp, backdrop) -> Pill:
    theme.set_reduced_motion(True)
    widget = Pill(backdrop, window=False, palette=theme.Palette.for_mode("dark"))
    widget.resize(780, widget.sizeHint().height())
    widget.show()
    yield widget
    theme.set_reduced_motion(None)


def test_bar_has_the_duplex_controls_and_accessible_names(pill: Pill) -> None:
    assert pill._mic.accessibleName() == "Mute microphone"
    assert pill._voice.accessibleName() == "Reply voice"
    assert pill._field.accessibleName() == "Message localdive"
    assert pill._close.accessibleName() == "Close localdive"
    assert pill._field.placeholderText() == "Type a request"
    assert pill.bar_radius == 28
    assert pill._voice.size() == pill._close.size()


def test_window_is_frameless_translucent_and_always_on_top(qapp) -> None:
    widget = Pill()
    flags = widget.windowFlags()

    assert flags & Qt.WindowType.Tool
    assert flags & Qt.WindowType.FramelessWindowHint
    assert flags & Qt.WindowType.WindowStaysOnTopHint
    assert widget.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert widget.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    widget.deleteLater()


def test_session_state_selects_the_highest_priority_state(pill: Pill) -> None:
    pill.set_session_state(
        listening=True, speaking=False, acting=False, mic_muted=False, reply_voice=True
    )
    assert pill.state == "listening"

    pill.set_session_state(
        listening=True, speaking=False, acting=True, mic_muted=False, reply_voice=True
    )
    assert pill.state == "acting"

    pill.set_session_state(
        listening=True, speaking=True, acting=True, mic_muted=False, reply_voice=True
    )
    assert pill.state == "speaking"
    assert pill._voice.isChecked()
    assert not pill._mic.isChecked()


def test_partial_transcript_is_muted_and_final_is_full_strength(pill: Pill) -> None:
    pill.set_transcript("open the cal", final=False)
    assert pill._transcript.text() == "open the cal"
    assert pill._transcript.property("partial") is True

    pill.set_transcript("open the calculator", final=True)
    assert pill._transcript.text() == "open the calculator"
    assert pill._transcript.property("partial") is False


def test_audio_level_updates_the_mic_waveform(pill: Pill) -> None:
    pill.set_audio_level(0.73)
    assert pill._mic.level == pytest.approx(0.73)

    pill.set_audio_level(2.0)
    assert pill._mic.level == 1.0


def test_text_submit_escape_and_toggles_call_the_public_signals(pill: Pill) -> None:
    submitted: list[str] = []
    cancelled: list[bool] = []
    muted: list[bool] = []
    voice: list[bool] = []
    pill.text_submitted.connect(submitted.append)
    pill.cancel_requested.connect(lambda: cancelled.append(True))
    pill.mic_muted_changed.connect(muted.append)
    pill.reply_voice_changed.connect(voice.append)

    pill._field.setText("  open settings  ")
    QTest.keyClick(pill._field, Qt.Key.Key_Return)
    QTest.keyClick(pill._field, Qt.Key.Key_Escape)
    pill._mic.click()
    pill._voice.click()

    assert submitted == ["open settings"]
    assert cancelled == [True]
    assert muted == [True]
    assert voice == [False]


def test_reply_stream_actions_results_and_history(pill: Pill) -> None:
    for index in range(6):
        pill.set_transcript(f"request {index}", final=True)
        pill.begin_response(f"r{index}", "answer")
        pill.append_response_text(f"reply {index}")
        pill.finish_response_text(f"reply {index}")
        pill.finish_response("completed")

    assert pill.reply.isVisible()
    assert len(pill.reply.exchanges) == 5
    assert pill.reply.exchanges[0].request == "request 1"
    assert pill.reply.current_text == "reply 5"

    pill.begin_response("actions", "act")
    pill.set_actions([{"id": "c1", "kind": "click", "label": "Click Send"}])
    assert pill.reply.action_chips["c1"].state is ActionState.RUNNING
    pill.set_action_results([{"id": "c1", "ok": True}])
    assert pill.reply.action_chips["c1"].state is ActionState.DONE


def test_reply_uses_four_collapsed_lines_and_longer_answer_retention(pill: Pill) -> None:
    pill.begin_response("r1", "answer")
    pill.append_response_text("A streamed answer that stays readable while localdive is speaking.")
    pill.finish_response("completed")

    assert pill.reply.collapsed_line_limit == 4
    assert pill.reply.retention_timer.interval() > 6000

    QTest.mouseClick(pill.reply, Qt.MouseButton.LeftButton)
    assert pill.reply.expanded is True

    pill.reply.expanded = False
    pill.reply.setFocus()
    QTest.keyClick(pill.reply, Qt.Key.Key_Return)
    assert pill.reply.expanded is True


def test_confirm_is_inline_and_returns_the_selected_option(pill: Pill, qapp) -> None:
    answers: list[tuple[str, str]] = []
    pill.confirm_answered.connect(lambda response_id, choice: answers.append((response_id, choice)))

    pill.begin_response("r7", "act")
    qapp.processEvents()
    pill.show_confirm("r7", "Send this message?", ["Allow", "Deny"])
    assert pill.reply.confirm is not None
    assert pill.reply.confirm.isVisible()
    assert pill.reply.confirm.buttons[0].isVisible()
    pill.reply.confirm.buttons[0].click()

    assert answers == [("r7", "Allow")]
    assert pill.reply.confirm is None


def test_compact_width_keeps_every_control_inside_the_bar(pill: Pill) -> None:
    pill.resize(366, pill.sizeHint().height())
    pill.show()
    QTest.qWait(20)

    assert pill._close.geometry().right() <= pill.width()
    assert pill._field.width() >= 72
    assert not pill._status_label.isVisible()


def test_idle_orb_collapses_and_expands_without_hiding_the_window(pill: Pill) -> None:
    original_width = pill.width()

    pill.collapse_to_orb()

    assert pill.is_collapsed is True
    assert pill.isVisible()
    assert pill.width() < original_width
    assert pill._orb.isVisible()
    assert not pill._bar.isVisible()

    QTest.mouseClick(pill._orb, Qt.MouseButton.LeftButton)

    assert pill.is_collapsed is False
    assert pill._bar.isVisible()
    assert pill.width() == original_width


def test_mic_chip_shows_the_label_of_the_selected_locale(qapp) -> None:
    widget = Pill(window=False)
    assert widget._mic.label == "Mic"

    widget.set_locale("tr")
    assert widget._mic.label == "Mikrofon"
    widget.set_locale("ar")
    assert widget._mic.label == "الميكروفون"
    widget.set_locale("nl")
    assert widget._mic.label == "Mic"
    widget.deleteLater()


@pytest.mark.parametrize("width", [PILL_MAX_WIDTH, 366])
@pytest.mark.parametrize("locale", sorted(strings.MIC_LABELS))
def test_mic_chip_keeps_its_whole_label_and_the_bar_lays_out(qapp, locale: str, width: int) -> None:
    widget = Pill(window=False)
    widget.set_locale(locale)
    widget.resize(width, widget.height())
    widget.show()
    QTest.qWait(20)
    chip = widget._mic

    assert chip.label == strings.MIC_LABELS[locale]
    label_box = chip.label_rect()
    assert chip.fontMetrics().boundingRect(chip.label).width() <= label_box.width()
    assert chip.rect().contains(label_box)
    assert label_box.right() + 1 + MIC_BARS_GAP + MIC_BARS_WIDTH < chip.width()

    assert widget.width() == width
    assert widget._status_label.text() == strings.text(locale, "status_idle")
    assert widget._status_label.isVisible() == (width >= 620)
    assert widget._field.width() >= 72
    assert widget._transcript.width() >= widget._transcript.minimumWidth()
    assert widget._close.geometry().right() <= widget.width()

    widget.set_transcript(
        "open the calculator and work out seventeen times twenty three", final=True
    )
    # A very narrow bar with a wide font can leave the transcript no room at all.
    shown = QLabel.text(widget._transcript)
    assert shown == "" or shown.endswith("\u2026")
    widget.hide()
    widget.deleteLater()


def test_longest_locale_keeps_every_visible_control_and_label_in_bounds(qapp) -> None:
    widget = Pill(window=False)
    metrics = widget.fontMetrics()
    visible_keys = (
        "mic",
        "status_idle",
        "status_listening",
        "status_thinking",
        "status_acting",
        "status_speaking",
        "status_error",
        "input_placeholder",
        "route_act",
        "route_answer",
        "route_ask",
        "route_show",
        "route_error",
        "route_failed",
        "allow",
        "deny",
    )
    longest = max(
        strings.SUPPORTED_LOCALES,
        key=lambda locale: sum(
            metrics.horizontalAdvance(strings.text(locale, key)) for key in visible_keys
        ),
    )
    widget.set_locale(longest)
    widget.resize(PILL_MAX_WIDTH, widget.sizeHint().height())
    widget.show()
    QTest.qWait(20)

    for status in theme.Status:
        widget.set_state(status.value)
        assert (
            widget._status_label.fontMetrics().horizontalAdvance(widget._status_label.text())
            <= widget._status_label.contentsRect().width()
        )

    assert (
        widget._field.fontMetrics().horizontalAdvance(widget._field.placeholderText())
        <= widget._field.contentsRect().width() - 24
    )
    for control in (
        widget._mic,
        widget._dot,
        widget._status_label,
        widget._transcript,
        widget._field,
        widget._voice,
        widget._close,
    ):
        assert control.isVisible()
        assert widget._bar.rect().contains(control.geometry())

    widget.begin_response("r1", "show")
    widget.show_confirm("r1", "Continue?", [])
    widget.adjust_for_content()
    QTest.qWait(20)

    assert (
        widget.reply._route.fontMetrics().horizontalAdvance(widget.reply._route.text())
        <= widget.reply._route.width()
    )
    assert widget.reply.confirm is not None
    for button in widget.reply.confirm.buttons:
        assert button.isVisible()
        assert button.fontMetrics().horizontalAdvance(button.text()) <= button.width()

    widget.hide()
    widget.deleteLater()


def test_the_focus_callback_of_the_expanding_bar_ends_with_the_bar(qapp, capfd) -> None:
    widget = Pill(window=False)
    widget.show()
    widget.collapse_to_orb()
    QTest.mouseClick(widget._orb, Qt.MouseButton.LeftButton)

    shiboken6.delete(widget)
    QTest.qWait(20)

    assert "already deleted" not in capfd.readouterr().err
