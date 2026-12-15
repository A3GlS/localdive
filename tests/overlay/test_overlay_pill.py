import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from localdive.overlay import theme
from localdive.overlay.pill import ActionState, Pill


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
