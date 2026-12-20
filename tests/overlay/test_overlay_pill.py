import time
from collections.abc import Callable

import pytest
import shiboken6
from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QStyle, QWidget

from localdive.overlay import strings, theme
from localdive.overlay.pill import (
    BOTTOM_GAP,
    MIC_BARS_GAP,
    PILL_MAX_WIDTH,
    SCREEN_GAP,
    ActionState,
    Pill,
)


class FakeScreen:
    """A screen in logical pixels. A panel takes its lower 40 pixels."""

    def __init__(self, width: int = 1440, height: int = 900) -> None:
        self._geometry = QRect(0, 0, width, height)

    def availableGeometry(self) -> QRect:
        return self._geometry.adjusted(0, 0, 0, -40)


def wait_for(condition: Callable[[], bool], message: str) -> None:
    deadline = time.monotonic() + 1
    while not condition():
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            pytest.fail(message)
        QTest.qWait(min(10, max(1, int(remaining * 1000))))


@pytest.fixture
def pill(qapp) -> Pill:
    theme.set_reduced_motion(True)
    widget = Pill(palette=theme.Palette.for_mode("dark"))
    widget.place(FakeScreen())
    widget.show()
    yield widget
    widget.hide()
    widget.deleteLater()
    theme.set_reduced_motion(None)


def test_bar_has_the_duplex_controls_and_accessible_names(pill: Pill) -> None:
    assert pill._mic.accessibleName() == "Mute microphone"
    assert pill._voice.accessibleName() == "Reply voice"
    assert pill._settings.accessibleName() == strings.text(pill._locale, "settings_models")
    assert pill._field.accessibleName() == "Message localdive"
    assert pill._close.accessibleName() == "Close localdive"
    assert pill._field.placeholderText() == "Type a request"
    assert pill.bar_radius == 28
    assert pill._voice.size() == pill._close.size()
    opened: list[bool] = []
    pill.settings_requested.connect(lambda: opened.append(True))
    pill._settings.click()
    assert opened == [True]


def test_compact_bar_keeps_settings_and_hides_transcript(qapp) -> None:
    widget = Pill()
    widget.place(FakeScreen(width=380))

    assert not widget._settings.isHidden()
    assert widget._transcript.isHidden()
    widget.deleteLater()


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


@pytest.mark.parametrize(("sentences", "fades"), [(1, False), (3, False), (40, True)])
def test_the_last_line_of_an_answer_fades_only_when_more_follows(
    pill: Pill, sentences: int, fades: bool
) -> None:
    pill.begin_response("r1", "answer")
    pill.finish_response_text("Ankara is the capital of Turkey. " * sentences)
    QTest.qWait(20)
    text = pill.reply._text
    shown = text.grab().toImage()
    text.fade_enabled = False

    assert (shown != text.grab().toImage()) is fades


def test_confirm_is_inline_and_returns_the_selected_option(pill: Pill, qapp) -> None:
    answers: list[tuple[str, str]] = []
    pill.confirm_answered.connect(lambda response_id, choice: answers.append((response_id, choice)))

    pill.begin_response("r7", "act")
    qapp.processEvents()
    pill.show_confirm("r7", "Send this message?", ["Allow", "Deny"])
    question = pill.reply.confirm
    assert question is not None
    assert question.isVisible()
    assert question.buttons[0].isVisible()
    question.buttons[0].click()

    assert answers == [("r7", "Allow")]
    assert pill.reply.confirm is None
    assert question.isHidden()


def test_the_bar_paints_nothing_while_nothing_changes(pill: Pill) -> None:
    pill.begin_response("r1", "answer")
    pill.finish_response_text("Ankara is the capital of Turkey. " * 40)
    pill._arrange()
    watch = Watch(pill)
    pill.reply.update()
    quiet_window = 0.06
    deadline = time.monotonic() + 1
    while True:
        now = time.monotonic()
        last_paint = watch.last_painted.get(pill.reply)
        if last_paint is not None and now - last_paint >= quiet_window:
            break
        if now >= deadline:
            pytest.fail("reply card did not stop repainting")
        QTest.qWait(5)
    watch.painted.clear()
    QTest.qWait(60)

    assert watch.painted == {}


def test_new_actions_take_the_place_of_the_old_ones_at_once(pill: Pill) -> None:
    pill.set_actions([{"id": "c1", "kind": "click", "label": "Click Send"}])
    old = pill.reply.action_chips["c1"]
    pill.set_actions([{"id": "c2", "kind": "click", "label": "Click Close"}])

    assert old.isHidden()
    assert pill.reply.action_chips["c2"].isVisible()


def test_compact_width_keeps_every_control_inside_the_bar(pill: Pill) -> None:
    pill.place(FakeScreen(390, 844))
    QTest.qWait(20)

    assert pill._close.geometry().right() <= pill.width()
    assert pill._field.width() >= 72
    assert not pill._status_label.isVisible()


def test_idle_orb_collapses_and_expands_without_hiding_the_window(pill: Pill) -> None:
    pill.collapse_to_orb()

    assert pill.is_collapsed is True
    assert pill.isVisible()
    assert pill._orb.isVisible()
    assert not pill._bar.isVisible()

    QTest.mouseClick(pill._orb, Qt.MouseButton.LeftButton)

    assert pill.is_collapsed is False
    assert pill._bar.isVisible()
    assert not pill._orb.isVisible()


class Watch(QObject):
    """Counts the moves and resizes of the window and notes where each part is painted."""

    def __init__(self, pill: Pill) -> None:
        super().__init__()
        self.pill = pill
        self.geometry_changes = 0
        self.unfinished_cards = 0
        self.painted: dict[QWidget, set[tuple[int, int, int, int]]] = {}
        self.last_painted: dict[QWidget, float] = {}
        for widget in (pill, pill.reply, pill._bar, pill._orb):
            widget.installEventFilter(self)

    def eventFilter(self, widget: QWidget, event: QEvent) -> bool:
        if widget is self.pill and event.type() in (QEvent.Type.Move, QEvent.Type.Resize):
            self.geometry_changes += 1
        if widget is not self.pill and event.type() == QEvent.Type.Paint:
            place = QRect(widget.mapToGlobal(QPoint(0, 0)), widget.size())
            self.painted.setdefault(widget, set()).add(place.getRect())
            self.last_painted[widget] = time.monotonic()
            if widget is self.pill.reply and place.height() != wanted_height(widget):
                self.unfinished_cards += 1
        return False


def wanted_height(card: QWidget) -> int:
    height = card.heightForWidth(card.width())
    return height if height > 0 else card.sizeHint().height()


@pytest.mark.parametrize("motion", [True, False])
@pytest.mark.parametrize("screen", [FakeScreen(), FakeScreen(800, 560), FakeScreen(390, 844)])
def test_every_state_paints_the_bar_at_the_same_place(
    qapp, screen: FakeScreen, motion: bool
) -> None:
    theme.set_reduced_motion(not motion)
    widget = Pill()
    widget.place(screen)
    widget.show()
    QTest.qWait(20)
    watch = Watch(widget)
    sentence = "Ankara is the capital of Turkey. "

    for change in (
        lambda: widget.set_transcript("What is the capital of Turkey?", final=True),
        lambda: widget.begin_response("r1", "answer"),
        lambda: widget.append_response_text(sentence),
        lambda: widget.append_response_text(sentence * 8),
        lambda: widget.finish_response("completed"),
        lambda: widget.begin_response("r2", "act"),
        lambda: widget.set_actions([{"id": "c1", "kind": "click", "label": "Click Send"}]),
        lambda: widget.show_confirm("r2", "Send this message?", ["Allow", "Deny"]),
        lambda: widget.reply.confirm.buttons[-1].click(),
        lambda: widget.reply.fade(False),
    ):
        change()
        widget.reply.update()  # the spinner of an action asks for a paint at any moment
        wait_for(
            lambda: all(
                part._fade is None for part in (widget.reply, widget._bar, widget._orb)
            ),
            "overlay transition did not finish",
        )
        QTest.qWait(30)

    widget.collapse_to_orb()
    wait_for(
        lambda: all(part._fade is None for part in (widget.reply, widget._bar, widget._orb))
        and widget._orb.isVisible()
        and widget._orb in watch.painted,
        "collapsed orb did not paint",
    )
    widget.expand_from_orb()
    wait_for(
        lambda: all(part._fade is None for part in (widget.reply, widget._bar, widget._orb))
        and widget._bar.isVisible()
        and not widget._orb.isVisible()
        and widget._bar in watch.painted,
        "expanded bar did not paint",
    )
    QTest.qWait(250)

    area = screen.availableGeometry()
    assert area.contains(widget.geometry())
    assert watch.geometry_changes == 0
    assert watch.unfinished_cards == 0
    (bar,), (orb,) = watch.painted[widget._bar], watch.painted[widget._orb]
    bar, orb = QRect(*bar), QRect(*orb)
    assert area.bottom() - bar.bottom() == BOTTOM_GAP
    assert abs(bar.center().x() - area.center().x()) <= 1
    assert orb.bottom() == bar.bottom()
    assert abs(orb.center().x() - bar.center().x()) <= 1
    cards = [QRect(*card) for card in watch.painted[widget.reply]]
    assert {card.width() for card in cards} == {bar.width()}
    assert len({card.bottom() for card in cards}) == 1
    assert all(card.bottom() < bar.top() and area.contains(card) for card in cards)
    widget.hide()
    widget.deleteLater()
    theme.set_reduced_motion(None)


def test_the_window_takes_clicks_on_its_visible_parts_only(pill: Pill) -> None:
    pill.begin_response("r1", "answer")
    QTest.qWait(20)
    bar = pill._bar.geometry().center()
    card = pill.reply.geometry().center()
    assert pill.mask().contains(bar)
    assert pill.mask().contains(card)
    assert not pill.mask().contains(QPoint(card.x(), 10))

    pill.reply.reset()
    pill.collapse_to_orb()
    QTest.qWait(20)
    assert pill.mask().contains(pill._orb.geometry().center())
    assert not pill.mask().contains(card)
    assert not pill.mask().contains(QPoint(40, bar.y()))


def test_mic_chip_shows_the_label_of_the_selected_locale(qapp) -> None:
    widget = Pill()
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
    widget = Pill()
    widget.set_locale(locale)
    widget.place(FakeScreen(width + 2 * SCREEN_GAP))
    widget.show()
    QTest.qWait(20)
    chip = widget._mic

    assert chip.label == strings.MIC_LABELS[locale]
    label_box = chip.label_rect()
    assert chip.fontMetrics().boundingRect(chip.label).width() <= label_box.width()
    assert chip.rect().contains(label_box)
    bars_box = chip.bars_rect()
    assert chip.rect().contains(bars_box)
    assert not label_box.intersects(bars_box)
    if chip.layoutDirection() is Qt.LayoutDirection.RightToLeft:
        assert bars_box.right() + MIC_BARS_GAP < label_box.left()
    else:
        assert label_box.right() + MIC_BARS_GAP < bars_box.left()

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
    if chip.layoutDirection() is Qt.LayoutDirection.RightToLeft:
        assert shown == "" or shown.startswith("\u2026")
    else:
        assert shown == "" or shown.endswith("\u2026")
    widget.hide()
    widget.deleteLater()


def test_arabic_mirrors_the_bar_reply_header_and_confirm_prompt(qapp) -> None:
    widget = Pill()
    widget.set_locale("ar")
    widget.show()
    widget.begin_response("r1", "act")
    widget.set_actions([{"id": "c1", "kind": "click", "label": "انقر هنا"}])
    widget.show_confirm("r1", "هل تريد المتابعة؟", ["Allow", "Deny"])
    QTest.qWait(20)

    assert widget.layoutDirection() is Qt.LayoutDirection.RightToLeft
    assert widget._mic.geometry().center().x() > widget._close.geometry().center().x()
    assert widget._dot.geometry().center().x() > widget._status_label.geometry().center().x()
    assert widget.reply._title.geometry().center().x() > widget.reply._route.geometry().center().x()
    chip = widget.reply.action_chips["c1"]
    assert chip._visual_rect(QRect(8, 7, 14, 14)).center().x() > chip.rect().center().x()
    assert QStyle.visualAlignment(
        widget.layoutDirection(), widget._field.alignment()
    ) & Qt.AlignmentFlag.AlignRight
    assert widget.reply.confirm is not None
    prompt = widget.reply.confirm.findChild(QLabel, "confirmPrompt")
    assert prompt is not None
    assert QStyle.visualAlignment(
        prompt.layoutDirection(), prompt.alignment()
    ) & Qt.AlignmentFlag.AlignRight
    assert (
        widget.reply.confirm.buttons[0].geometry().center().x()
        > widget.reply.confirm.buttons[1].geometry().center().x()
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
        assert widget._bar.rect().contains(control.geometry())

    widget.hide()
    widget.deleteLater()


@pytest.mark.parametrize("locale", ["en", "de"])
def test_ltr_bar_reply_and_confirm_grabs_stay_unchanged(qapp, locale: str) -> None:
    theme.set_reduced_motion(True)
    widget = Pill(palette=theme.Palette.for_mode("dark"))
    widget.set_locale(locale)
    widget.show()
    widget.begin_response("r1", "answer")
    widget.append_response_text("A short reply")
    widget.show_confirm("r1", "Continue?", ["Allow", "Deny"])
    QTest.qWait(20)

    widget.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    QTest.qWait(20)
    baseline = tuple(
        part.grab().toImage() for part in (widget._bar, widget.reply, widget.reply.confirm)
    )

    widget.set_locale(locale)
    QTest.qWait(20)
    current = tuple(
        part.grab().toImage() for part in (widget._bar, widget.reply, widget.reply.confirm)
    )

    assert current == baseline
    widget.hide()
    widget.deleteLater()
    theme.set_reduced_motion(None)


def test_longest_locale_keeps_every_visible_control_and_label_in_bounds(qapp) -> None:
    widget = Pill()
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
    widget = Pill()
    widget.show()
    widget.collapse_to_orb()
    QTest.mouseClick(widget._orb, Qt.MouseButton.LeftButton)

    shiboken6.delete(widget)
    QTest.qWait(20)

    assert "already deleted" not in capfd.readouterr().err


def test_bar_drags_the_window_by_its_background(pill: Pill) -> None:
    start = pill.pos()
    local = QPointF(5, pill._bar_top + pill._bar.height() / 2)
    global_start = QPointF(pill.mapToGlobal(local.toPoint()))
    press = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        local,
        global_start,
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    pill.mousePressEvent(press)
    global_moved = global_start + QPointF(40, -25)
    move = QMouseEvent(
        QEvent.Type.MouseMove,
        local,
        global_moved,
        Qt.MouseButton.NoButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    pill.mouseMoveEvent(move)
    release = QMouseEvent(
        QEvent.Type.MouseButtonRelease,
        local,
        global_moved,
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    pill.mouseReleaseEvent(release)

    assert pill.pos() == start + QPoint(40, -25)
    assert pill._drag_offset is None


def test_press_outside_the_bar_does_not_drag(pill: Pill) -> None:
    start = pill.pos()
    local = QPointF(5, 0)
    global_start = QPointF(pill.mapToGlobal(local.toPoint()))
    press = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        local,
        global_start,
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    pill.mousePressEvent(press)
    move = QMouseEvent(
        QEvent.Type.MouseMove,
        local,
        global_start + QPointF(40, 25),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    pill.mouseMoveEvent(move)

    assert pill.pos() == start


def test_the_orb_can_be_dragged_after_the_bar_folds(pill: Pill) -> None:
    pill.collapse_to_orb()
    QTest.qWait(20)
    assert pill._orb.isVisibleTo(pill)
    start = pill.pos()
    local = QPointF(pill._orb.mapTo(pill, pill._orb.rect().center()))
    global_start = QPointF(pill.mapToGlobal(local.toPoint()))
    press = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        local,
        global_start,
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    pill.mousePressEvent(press)
    global_moved = global_start + QPointF(30, -20)
    pill.mouseMoveEvent(
        QMouseEvent(
            QEvent.Type.MouseMove,
            local,
            global_moved,
            Qt.MouseButton.NoButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )
    pill.mouseReleaseEvent(
        QMouseEvent(
            QEvent.Type.MouseButtonRelease,
            local,
            global_moved,
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )

    assert pill.pos() == start + QPoint(30, -20)
