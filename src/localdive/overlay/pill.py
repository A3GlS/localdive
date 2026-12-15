"""The pill: a compact always-on-top bar with status, transcript, mode switch, field and Stop."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEasingCurve, QRect, QSize, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QPainter, QScreen
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QWidget,
)

from localdive.overlay import theme
from localdive.overlay.theme import (
    CONTROL_RADIUS,
    DOT_SIZE,
    FONT_PX,
    PILL_HEIGHT,
    PILL_RADIUS,
    Palette,
    Status,
    classify_status,
    font,
    motion_duration,
    reduced_motion,
    rgba,
)

MODES = ("do", "show")

PILL_MAX_WIDTH = 720

_MARGIN_X = 20
_MARGIN_TOP = 10
_MARGIN_BOTTOM = 22
_SPACING = 8

_MIN_LABEL_WIDTH = 40


def css(color: QColor) -> str:
    """A QColor as a Qt style sheet colour."""
    return f"rgba({color.red()},{color.green()},{color.blue()},{color.alpha()})"


def rule(selector: str, *declarations: str) -> str:
    """One style sheet rule."""
    return f"{selector} {{ {'; '.join(declarations)}; }}"


class StatusDot(QWidget):
    def __init__(self, color: QColor, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = QColor(color)
        self.setFixedSize(DOT_SIZE, DOT_SIZE)

    def set_color(self, color: QColor) -> None:
        self._color = QColor(color)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._color)
        painter.drawEllipse(0, 0, DOT_SIZE - 1, DOT_SIZE - 1)


class ElidedLabel(QLabel):
    """One line of text, elided on the right when it does not fit.

    ``width`` is the preferred width when the pill has room. The label gives it up when the
    window is squeezed and the text elides instead.
    """

    def __init__(
        self, text: str = "", parent: QWidget | None = None, *, width: int = 0
    ) -> None:
        super().__init__(parent)
        self._full = text
        self._width = width
        if width:
            self.setMaximumWidth(width)
        super().setText(text)

    def sizeHint(self) -> QSize:  # noqa: N802
        hint = super().sizeHint()
        if self._width:
            hint.setWidth(self._width)
        return hint

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        # Shrinkable, down to the room an ellipsis needs, so the pill stays inside its
        # maximum width without the label going blank.
        return QSize(min(self._width, _MIN_LABEL_WIDTH), super().minimumSizeHint().height())

    def setText(self, text: str) -> None:  # noqa: N802
        self._full = text
        super().setText(
            self.fontMetrics().elidedText(
                text, Qt.TextElideMode.ElideRight, max(self.width() - 2, 1)
            )
        )

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        super().setText(
            self.fontMetrics().elidedText(
                self._full, Qt.TextElideMode.ElideRight, max(self.width() - 2, 1)
            )
        )

    def text(self) -> str:
        return self._full


class PillLayout(QHBoxLayout):
    """A row layout whose total size hint keeps the preferred size.

    QLayout.totalSizeHint collapses shrinkable items toward their minimum, which is what
    adjustSize() uses, so the elidable labels would collapse to nothing under a wide font.
    """

    def totalSizeHint(self) -> QSize:  # noqa: N802
        return self.sizeHint()


class Pill(QWidget):
    """Bottom-centre bar. Dark glass, 160 ms transitions, instant when motion is reduced.

    Every change comes in through ``set_status``, ``set_transcript`` and ``set_mode``; the
    widget emits ``text_submitted``, ``stop_clicked`` and ``mode_changed``.
    """

    text_submitted = Signal(str)
    stop_clicked = Signal()
    mode_changed = Signal(str)

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        mode: str = "do",
        palette: Palette | None = None,
        window: bool = True,
    ) -> None:
        super().__init__(parent)
        self._p = palette if palette is not None else Palette()
        self._mode = mode if mode in MODES else "do"
        self._window = window
        self._status_text = ""
        self._dot_color = QColor(self._p.text_dim)
        self._border_color = QColor(self._p.border)
        self._listening = False
        self._pulse: QVariantAnimation | None = None
        self._anims: list[QVariantAnimation] = []

        if window:
            self.setWindowFlags(
                Qt.WindowType.Tool
                | Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.WindowStaysOnTopHint
            )
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            # Qt::Tool windows hide when the app deactivates on macOS unless this is set.
            self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        else:
            self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("localdive")
        self.setObjectName("pill")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFont(font(FONT_PX))
        self._build()
        self._apply_stylesheet()
        self.set_mode(self._mode)
        self.setMinimumHeight(PILL_HEIGHT + _MARGIN_TOP + _MARGIN_BOTTOM)
        self.setMaximumWidth(PILL_MAX_WIDTH)
        self.resize(self.sizeHint())

    # ---------------------------------------------------------------- build

    def _build(self) -> None:
        self._dot = StatusDot(self._dot_color, self)
        self._dot_opacity = QGraphicsOpacityEffect(self._dot)
        self._dot.setGraphicsEffect(self._dot_opacity)

        self._status_label = ElidedLabel("Ready", self, width=92)
        self._status_label.setObjectName("status")
        self._status_label.setFont(font(FONT_PX, theme.FONT_WEIGHT))
        self._status_label.setAccessibleName("Status")
        self._status_opacity = QGraphicsOpacityEffect(self._status_label)
        self._status_label.setGraphicsEffect(self._status_opacity)

        self._transcript = ElidedLabel("", self, width=150)
        self._transcript.setObjectName("transcript")
        self._transcript.setAccessibleName("Transcript")
        self._transcript_opacity = QGraphicsOpacityEffect(self._transcript)
        self._transcript.setGraphicsEffect(self._transcript_opacity)

        separator = QFrame(self)
        separator.setFrameShape(QFrame.Shape.VLine)
        separator.setObjectName("separator")
        separator.setFixedWidth(1)
        separator.setFixedHeight(20)

        self._mode_do = QPushButton("Do", self)
        self._mode_show = QPushButton("Show me", self)
        self._mode_do.setObjectName("segment")
        self._mode_show.setObjectName("segment")
        self._mode_do.setCheckable(True)
        self._mode_show.setCheckable(True)
        self._mode_do.setAutoExclusive(True)
        self._mode_show.setAutoExclusive(True)
        self._mode_do.setAccessibleName("Do mode")
        self._mode_show.setAccessibleName("Show me mode")
        group = QButtonGroup(self)
        group.addButton(self._mode_do)
        group.addButton(self._mode_show)
        group.buttonToggled.connect(self._on_mode_toggled)

        self._field = QLineEdit(self)
        self._field.setObjectName("task")
        self._field.setPlaceholderText("Type a task")
        self._field.setAccessibleName("Task")
        self._field.setFixedWidth(140)
        self._field.returnPressed.connect(self._submit)

        self._stop = QPushButton("Stop", self)
        self._stop.setObjectName("stop")
        self._stop.setAccessibleName("Stop")
        self._stop.clicked.connect(self.stop_clicked)

        layout = PillLayout(self)
        layout.setContentsMargins(_MARGIN_X + 12, _MARGIN_TOP, _MARGIN_X, _MARGIN_BOTTOM)
        layout.setSpacing(_SPACING)
        layout.addWidget(self._dot)
        layout.addWidget(self._status_label)
        layout.addWidget(self._transcript)
        layout.addWidget(separator)
        layout.addWidget(self._mode_do)
        layout.addWidget(self._mode_show)
        layout.addSpacing(2)
        layout.addWidget(self._field)
        layout.addWidget(self._stop)
        self.setTabOrder(self._mode_do, self._mode_show)
        self.setTabOrder(self._mode_show, self._field)
        self.setTabOrder(self._field, self._stop)

    def _apply_stylesheet(self) -> None:
        p = self._p
        text = p.text.name()
        dim = p.text_dim.name()
        accent = p.accent.name()
        controls = "QPushButton#segment, QLineEdit, QPushButton#stop"
        self.setStyleSheet(
            "\n".join(
                [
                    rule("QLabel", f"color: {text}", "background: transparent"),
                    rule("QLabel#transcript", f"color: {dim}"),
                    rule("QFrame#separator", f"background: {css(p.border)}", "border: none"),
                    rule(
                        "QPushButton#segment", f"background: {css(p.segment_bg)}", f"color: {dim}"
                    ),
                    rule(
                        "QPushButton#segment:hover",
                        f"background: {css(rgba(p.segment_active, 120))}",
                    ),
                    rule(
                        "QPushButton#segment:checked",
                        f"background: {css(p.segment_active)}",
                        f"color: {text}",
                    ),
                    rule("QPushButton#segment:focus", f"border: 1px solid {accent}"),
                    rule("QLineEdit", f"background: {css(p.field_bg)}", f"color: {text}"),
                    rule("QLineEdit", f"selection-background-color: {accent}"),
                    rule(
                        "QLineEdit:focus",
                        f"background: {css(rgba(p.field_focus, 150))}",
                        f"border: 1px solid {accent}",
                    ),
                    rule(
                        "QPushButton#stop",
                        f"background: {p.stop.name()}",
                        "color: #FFFFFF",
                        "font-weight: 600",
                    ),
                    rule("QPushButton#stop:hover", f"background: {p.stop_hover.name()}"),
                    rule("QPushButton#stop:pressed", f"background: {p.stop.name()}"),
                    rule("QPushButton#stop:focus", f"border: 1px solid {text}"),
                    rule(
                        controls,
                        "border: 1px solid transparent",
                        f"border-radius: {CONTROL_RADIUS}px",
                    ),
                    rule("QPushButton#segment", "padding: 4px 10px"),
                    rule("QLineEdit", "padding: 4px 8px"),
                    rule("QPushButton#stop", "padding: 4px 12px"),
                ]
            )
        )

    # ---------------------------------------------------------------- public

    @property
    def mode(self) -> str:
        return "do" if self._mode_do.isChecked() else "show"

    @property
    def status(self) -> str:
        return self._status_text

    @property
    def body_rect(self) -> QRect:
        return QRect(
            _MARGIN_X,
            _MARGIN_TOP,
            self.width() - 2 * _MARGIN_X,
            self.height() - _MARGIN_TOP - _MARGIN_BOTTOM,
        )

    def set_status(self, text: str) -> None:
        self._status_text = text
        status = classify_status(text)
        self._status_label.setText(text or "Ready")
        duration = motion_duration()
        self._animate(self._dot_color, self._p.for_status(status), self._dot.set_color, duration)
        border = self._p.listening if status is Status.LISTENING else self._p.border
        self._animate(self._border_color, border, self._set_border, duration)
        self._fade_in(self._status_opacity)
        self._set_listening(status is Status.LISTENING)

    def set_transcript(self, text: str) -> None:
        if text == self._transcript.text():
            return
        self._transcript.setText(text)
        self._transcript.setToolTip(text)
        self._fade_in(self._transcript_opacity)

    def set_mode(self, mode: str) -> None:
        if mode not in MODES:
            return
        (self._mode_do if mode == "do" else self._mode_show).setChecked(True)

    def focus_text(self) -> None:
        """Show the pill, bring it forward and focus the text field."""
        self.show()
        self.raise_()
        self.activateWindow()
        self._field.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self._field.selectAll()

    def place(self, screen: QScreen, margin: int = 48) -> None:
        """Move to the bottom centre of a screen."""
        self.adjustSize()
        geo = screen.geometry()
        self.move(
            geo.x() + (geo.width() - self.width()) // 2,
            geo.y() + geo.height() - self.height() - margin,
        )

    def show_pill(self) -> None:
        if not self._window or reduced_motion():
            self.show()
            return
        self.setWindowOpacity(0.0)
        self.show()
        self._run(self._number_animation(0.0, 1.0, motion_duration(), self.setWindowOpacity))

    def hide_pill(self) -> None:
        if not self._window or reduced_motion() or not self.isVisible():
            self.hide()
            return
        anim = self._number_animation(1.0, 0.0, motion_duration(), self.setWindowOpacity)
        anim.finished.connect(self.hide)
        self._run(anim)

    # ---------------------------------------------------------------- internals

    def _submit(self) -> None:
        text = self._field.text().strip()
        if not text:
            return
        self._field.clear()
        self.text_submitted.emit(text)

    def _on_mode_toggled(self, button: QAbstractButton, checked: bool) -> None:
        if checked and button.text() != self._mode:
            self._mode = self.mode
            self.mode_changed.emit(self._mode)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            # The global double-Escape handles stop; a single one just clears the field.
            self._field.clear()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        theme.draw_shadow(painter, self.body_rect, PILL_RADIUS)
        theme.draw_glass(painter, self.body_rect, PILL_RADIUS, self._p.bg, self._border_color)

    def _set_border(self, color: QColor) -> None:
        self._border_color = QColor(color)
        self.update()

    def _set_listening(self, listening: bool) -> None:
        if listening == self._listening:
            return
        self._listening = listening
        if self._pulse is not None:
            self._pulse.stop()
            self._pulse.deleteLater()
            self._pulse = None
        self._dot_opacity.setOpacity(1.0)
        if listening and not reduced_motion():
            self._pulse = self._number_animation(0.0, 1.0, theme.PULSE_MS, self._on_pulse)
            self._pulse.setLoopCount(-1)
            self._pulse.setEasingCurve(QEasingCurve.Type.InOutSine)
            self._pulse.start()

    def _on_pulse(self, value: float) -> None:
        self._dot_opacity.setOpacity(1.0 - 0.45 * value)
        self._border_color = rgba(self._p.listening, int(110 + 110 * (1.0 - value)))
        self.update()

    def _fade_in(self, effect: QGraphicsOpacityEffect) -> None:
        duration = motion_duration()
        if duration == 0:
            effect.setOpacity(1.0)
            return
        self._run(self._number_animation(0.3, 1.0, duration, effect.setOpacity))

    def _animate(
        self, start: QColor, end: QColor, apply: Callable[[QColor], None], duration: int
    ) -> None:
        if duration == 0:
            apply(QColor(end))
            return
        anim = QVariantAnimation(self)
        anim.setStartValue(QColor(start))
        anim.setEndValue(QColor(end))
        anim.setDuration(duration)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.valueChanged.connect(lambda value: apply(QColor(value)))
        self._run(anim)

    def _number_animation(
        self, start: float, end: float, duration: int, apply: Callable[[float], None]
    ) -> QVariantAnimation:
        anim = QVariantAnimation(self)
        anim.setStartValue(start)
        anim.setEndValue(end)
        anim.setDuration(duration)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.valueChanged.connect(lambda value: apply(float(value)))
        return anim

    def _run(self, anim: QVariantAnimation) -> None:
        self._anims = [a for a in self._anims if a.state() == QVariantAnimation.State.Running]
        self._anims.append(anim)
        anim.finished.connect(lambda: self._anims.remove(anim))
        anim.finished.connect(anim.deleteLater)
        anim.start()
