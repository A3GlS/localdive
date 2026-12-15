import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QLineEdit, QPushButton

from localdive.overlay import theme
from localdive.overlay.pill import ElidedLabel, Pill
from localdive.overlay.theme import PILL_HEIGHT, Palette, Status

LONG = "Click the blue Send button at the top right of the window and then type hello"


@pytest.fixture
def reduced() -> None:
    theme.set_reduced_motion(True)
    yield
    theme.set_reduced_motion(None)


@pytest.fixture
def pill(qapp, backdrop) -> Pill:
    widget = Pill(backdrop)
    widget.adjustSize()
    widget.show()
    return widget


def test_pill_builds_with_the_documented_controls(pill: Pill) -> None:
    assert pill.mode == "do"
    assert pill.status == ""
    assert pill._field.placeholderText() == "Type a task"
    assert pill._stop.text() == "Stop"
    assert [pill._mode_do.text(), pill._mode_show.text()] == ["Do", "Show me"]
    assert pill.body_rect.height() == PILL_HEIGHT
    assert pill.height() == PILL_HEIGHT + 32
    assert pill.width() <= 720


def test_status_dot_is_inset_from_the_pill_edge(pill: Pill) -> None:
    assert pill._dot.x() - pill.body_rect.left() == 12


def test_pill_is_a_frameless_always_on_top_tool_window(qapp) -> None:
    widget = Pill()
    flags = widget.windowFlags()
    assert flags & Qt.WindowType.Tool
    assert flags & Qt.WindowType.FramelessWindowHint
    assert flags & Qt.WindowType.WindowStaysOnTopHint
    assert widget.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert widget.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    assert widget.testAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
    widget.deleteLater()


def test_initial_mode_can_be_show_me_and_bad_values_fall_back(qapp, backdrop) -> None:
    assert Pill(backdrop, mode="show").mode == "show"
    assert Pill(backdrop, mode="yolo").mode == "do"


def test_mode_switch_emits_once_per_change(pill: Pill) -> None:
    seen: list[str] = []
    pill.mode_changed.connect(seen.append)

    pill.set_mode("show")
    pill.set_mode("show")  # already there
    pill._mode_do.click()
    pill.set_mode("nonsense")

    assert seen == ["show", "do"]
    assert pill.mode == "do"


def test_status_changes_label_dot_colour_and_border(pill: Pill, reduced) -> None:
    palette = pill._p
    assert pill._status_label.text() == "Ready"

    pill.set_status("Listening")

    assert pill.status == "Listening"
    assert pill._status_label.text() == "Listening"
    assert pill._dot._color.name() == palette.listening.name()
    assert pill._border_color.name() == palette.listening.name()

    pill.set_status("Clicking Send")
    assert pill._dot._color.name() == palette.acting.name()
    assert pill._border_color.name() == palette.border.name()

    pill.set_status("Error: no screen")
    assert pill._dot._color.name() == palette.error.name()

    pill.set_status("")
    assert pill._status_label.text() == "Ready"


def test_status_transitions_animate_when_motion_is_allowed(qapp, backdrop, pump) -> None:
    theme.set_reduced_motion(False)
    widget = Pill(backdrop)
    palette = Palette()
    try:
        widget.set_status("Listening")
        assert widget._dot._color.name() != palette.listening.name()  # mid-transition
        pump(0.4)
        assert widget._dot._color.name() == palette.listening.name()
        assert widget._pulse is not None  # the dot pulses while listening
        assert widget._pulse.loopCount() == -1
        assert 0.5 <= widget._dot_opacity.opacity() <= 1.0
        widget.set_status("Thinking")
        assert widget._pulse is None
        assert widget._dot_opacity.opacity() == 1.0
    finally:
        theme.set_reduced_motion(None)


def test_listening_does_not_pulse_under_reduced_motion(pill: Pill, reduced) -> None:
    pill.set_status("Listening")
    assert pill._pulse is None
    assert (
        pill._dot._color.name() == pill._p.listening.name()
    )  # no transition, final colour at once


def test_transcript_keeps_the_full_text_and_elides_the_display(pill: Pill, reduced) -> None:
    pill.set_transcript(LONG)

    assert pill._transcript.text() == LONG
    assert pill._transcript.toolTip() == LONG
    assert QLabel.text(pill._transcript).endswith("\u2026")


def test_elided_label_elides_to_its_width(qapp, pump) -> None:
    label = ElidedLabel(LONG)
    label.setFixedWidth(80)
    label.show()
    pump(0.05)
    assert label.text() == LONG  # the full text is kept
    assert QLabel.text(label).endswith("\u2026")
    assert label.fontMetrics().horizontalAdvance(QLabel.text(label)) <= 80

    label.setFixedWidth(1200)
    pump(0.05)
    assert QLabel.text(label) == LONG


def test_enter_in_the_field_submits_and_clears(pill: Pill) -> None:
    seen: list[str] = []
    pill.text_submitted.connect(seen.append)

    pill._field.setText("  open settings  ")
    QTest.keyClick(pill._field, Qt.Key.Key_Return)

    assert seen == ["open settings"]
    assert pill._field.text() == ""

    QTest.keyClick(pill._field, Qt.Key.Key_Return)
    assert seen == ["open settings"]  # an empty field submits nothing


def test_escape_clears_the_field(pill: Pill) -> None:
    pill._field.setText("scratch")
    pill._field.setFocus()

    QTest.keyClick(pill._field, Qt.Key.Key_Escape)

    assert pill._field.text() == ""


def test_stop_button_emits(pill: Pill) -> None:
    seen: list[bool] = []
    pill.stop_clicked.connect(lambda: seen.append(True))
    QTest.mouseClick(pill._stop, Qt.MouseButton.LeftButton)
    assert seen == [True]


def test_controls_are_reachable_by_tab_in_a_sensible_order(pill: Pill) -> None:
    chain = [pill._mode_do]
    for _ in range(3):
        chain.append(chain[-1].nextInFocusChain())

    assert chain[1:] == [pill._mode_show, pill._field, pill._stop]
    assert pill.focusPolicy() == Qt.FocusPolicy.StrongFocus


def test_controls_have_accessible_names(pill: Pill) -> None:
    assert pill._status_label.accessibleName() == "Status"
    assert pill._transcript.accessibleName() == "Transcript"
    assert pill._field.accessibleName() == "Task"
    assert pill._stop.accessibleName() == "Stop"
    assert pill._mode_show.accessibleName() == "Show me mode"


def test_pill_paints_dark_glass_with_transparent_margins(qapp, reduced) -> None:
    widget = Pill()
    image = widget.grab().toImage()
    body = widget.body_rect
    # A gap between controls, so the glass itself is sampled and no field or label.
    glass = image.pixelColor(body.left() + 111, body.center().y())
    corner = image.pixelColor(1, 1)
    above = image.pixelColor(body.center().x(), body.top() - 3)

    assert glass.lightness() < 40  # dark glass
    assert glass.alpha() > 200
    assert corner.alpha() == 0
    assert 0 < above.alpha() < 60  # a faint shadow
    widget.deleteLater()


def test_place_puts_the_pill_bottom_centre(qapp, reduced) -> None:
    widget = Pill()
    screen = qapp.primaryScreen()

    widget.place(screen, margin=60)

    geo = screen.geometry()
    assert widget.x() == geo.x() + (geo.width() - widget.width()) // 2
    assert widget.y() == geo.y() + geo.height() - widget.height() - 60
    widget.deleteLater()


def test_show_and_hide_are_instant_under_reduced_motion(qapp, reduced) -> None:
    widget = Pill()
    widget.show_pill()
    assert widget.isVisible()
    assert widget.windowOpacity() == 1.0
    widget.hide_pill()
    assert not widget.isVisible()
    widget.deleteLater()


def test_show_and_hide_fade_when_motion_is_allowed(qapp, pump) -> None:
    theme.set_reduced_motion(False)
    widget = Pill()
    try:
        widget.show_pill()
        assert widget.windowOpacity() < 1.0
        pump(0.4)
        assert widget.windowOpacity() == 1.0
        widget.hide_pill()
        pump(0.4)
        assert not widget.isVisible()
    finally:
        theme.set_reduced_motion(None)
        widget.deleteLater()


def test_button_and_field_types(pill: Pill) -> None:
    assert isinstance(pill._stop, QPushButton)
    assert isinstance(pill._field, QLineEdit)
    assert pill._mode_do.isCheckable() and pill._mode_show.isCheckable()
    assert pill._mode_do.autoExclusive()


def test_status_colours_follow_the_palette(pill: Pill, reduced) -> None:
    for text, status in (
        ("Thinking", Status.THINKING),
        ("Speaking", Status.SPEAKING),
        ("Done", Status.DONE),
    ):
        pill.set_status(text)
        assert pill._dot._color.name() == pill._p.for_status(status).name()
