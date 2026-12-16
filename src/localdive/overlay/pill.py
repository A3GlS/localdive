"""The floating duplex bar, streamed reply card, and action status chips."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from enum import Enum

from PySide6.QtCore import (
    QEasingCurve,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPen, QScreen
from PySide6.QtWidgets import (
    QAbstractButton,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from localdive.overlay import strings, theme
from localdive.overlay.confirm import InlineConfirm
from localdive.overlay.theme import Palette, Status, font, rgba

PILL_MAX_WIDTH = 800
PILL_MIN_WIDTH = 350
ANSWER_RETENTION_MS = 12_000
DEFAULT_RETENTION_MS = 6_000
ORB_SIZE = 64
TRANSCRIPT_MIN_WIDTH = 55
STATUS_LABEL_MIN_WIDTH = 64
FIELD_MIN_WIDTH = 72
FIELD_MAX_WIDTH = 320
FIELD_TEXT_PADDING = 28
MIC_CHIP_HEIGHT = 38
MIC_LABEL_MIN_WIDTH = 28
# The painter's hinted text width can differ from the font metrics by a fraction of a pixel.
MIC_LABEL_SLACK = 2
MIC_LABEL_X = 10
MIC_BARS_GAP = 6
MIC_BARS_WIDTH = 16
MIC_TRAILING_PAD = 12
# Leading pad, gap, level bars and trailing pad around the label.
MIC_CHIP_FRAME_WIDTH = MIC_LABEL_X + MIC_BARS_GAP + MIC_BARS_WIDTH + MIC_TRAILING_PAD


def css(color: QColor) -> str:
    return f"rgba({color.red()},{color.green()},{color.blue()},{color.alpha()})"


def rule(selector: str, *declarations: str) -> str:
    return f"{selector} {{ {'; '.join(declarations)}; }}"


def tinted_standard_icon(widget: QWidget, standard: QStyle.StandardPixmap, color: QColor) -> QIcon:
    pixmap = widget.style().standardIcon(standard).pixmap(18, 18)
    painter = QPainter(pixmap)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    painter.fillRect(pixmap.rect(), color)
    painter.end()
    return QIcon(pixmap)


class GlassPanel(QWidget):
    """One rounded glass surface with room for its shadow."""

    def __init__(
        self,
        palette: Palette,
        radius: int,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.palette = palette
        self.radius = radius
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    @property
    def body_rect(self) -> QRect:
        margin = theme.PANEL_MARGIN
        return self.rect().adjusted(margin, margin - 2, -margin, -margin)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        theme.draw_glass(
            painter,
            self.body_rect,
            self.radius,
            self.palette.panel,
            self.palette.border,
        )


class StatusDot(QWidget):
    def __init__(self, palette: Palette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = QColor(palette.idle)
        self.setFixedSize(theme.DOT_SIZE + 4, theme.DOT_SIZE + 4)

    def set_color(self, color: QColor) -> None:
        self._color = QColor(color)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(rgba(self._color, 42))
        painter.drawEllipse(self.rect())
        inset = self.rect().adjusted(2, 2, -2, -2)
        painter.setBrush(self._color)
        painter.drawEllipse(inset)


class IdleOrb(GlassPanel):
    """The resident assistant's compact idle surface."""

    activated = Signal()

    def __init__(self, palette: Palette, parent: QWidget | None = None) -> None:
        super().__init__(palette, theme.PILL_RADIUS, parent)
        self._state_color = QColor(palette.listening)
        self._level = 0.0
        self.setFixedSize(ORB_SIZE, ORB_SIZE)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(strings.text(strings.DEFAULT_LOCALE, "show_localdive"))
        self.setToolTip(strings.text(strings.DEFAULT_LOCALE, "show_localdive"))

    def set_state_color(self, color: QColor) -> None:
        self._state_color = QColor(color)
        self.update()

    def set_level(self, level: float) -> None:
        self._level = max(0.0, min(1.0, float(level)))
        self.update()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.activated.emit()
        super().mousePressEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.activated.emit()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        center = self.rect().center()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(rgba(self._state_color, 45))
        painter.drawEllipse(center, 11, 11)
        painter.setBrush(self._state_color)
        painter.drawEllipse(center, 5, 5)
        painter.setPen(
            QPen(self._state_color, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        )
        level = max(0.12, self._level)
        for index, multiplier in enumerate((0.55, 1.0, 0.55)):
            height = 3 + 6 * level * multiplier
            x = center.x() - 15 + index * 4
            if self.layoutDirection() is Qt.LayoutDirection.RightToLeft:
                x = self.width() - 1 - x
            painter.drawLine(
                int(x),
                int(center.y() - height / 2),
                int(x),
                int(center.y() + height / 2),
            )


class ElidedLabel(QLabel):
    """Keep the source text while presenting an elided single line."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._full_text = text

    def setText(self, text: str) -> None:  # noqa: N802
        self._full_text = text
        self._refresh()

    def text(self) -> str:
        return self._full_text

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._refresh()

    def _refresh(self) -> None:
        elide = (
            Qt.TextElideMode.ElideLeft
            if self.layoutDirection() is Qt.LayoutDirection.RightToLeft
            else Qt.TextElideMode.ElideRight
        )
        display = self.fontMetrics().elidedText(
            self._full_text,
            elide,
            max(1, self.width() - 2),
        )
        QLabel.setText(self, display)


class CommandLineEdit(QLineEdit):
    cancel_pressed = Signal()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.clear()
            self.cancel_pressed.emit()
            return
        super().keyPressEvent(event)


class FadingLabel(QLabel):
    """A word-wrapped label that softens clipped text at its lower edge."""

    def __init__(self, palette: Palette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._p = palette
        self.fade_enabled = True

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        if not self.fade_enabled or self.sizeHint().height() <= self.maximumHeight():
            return
        fade_height = min(18, self.height())
        gradient = QLinearGradient(0, self.height() - fade_height, 0, self.height())
        gradient.setColorAt(0.0, rgba(self._p.panel, 0))
        gradient.setColorAt(1.0, self._p.panel)
        painter = QPainter(self)
        painter.fillRect(0, self.height() - fade_height, self.width(), fade_height, gradient)


class MicWaveButton(QAbstractButton):
    """A microphone toggle whose five bars follow the live RMS level."""

    def __init__(self, palette: Palette, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._p = palette
        self._level = 0.0
        self._label = strings.mic_label(strings.DEFAULT_LOCALE)
        self.setFont(font(theme.FONT_SMALL_PX, theme.FONT_WEIGHT))
        self.setCheckable(True)
        self.setFixedSize(self.width_for(self._label), MIC_CHIP_HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(strings.text(strings.DEFAULT_LOCALE, "mute_microphone"))
        self.setToolTip(strings.text(strings.DEFAULT_LOCALE, "mute_microphone"))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    @property
    def label(self) -> str:
        return self._label

    def set_label(self, label: str) -> None:
        """Show another word for the microphone. The chip widens to keep the whole label."""
        self._label = label
        self.setFixedSize(self.width_for(label), MIC_CHIP_HEIGHT)
        self.update()

    def width_for(self, label: str) -> int:
        """The chip width that fits a label beside the level bars."""
        metrics = self.fontMetrics()
        text = max(metrics.horizontalAdvance(label), metrics.boundingRect(label).width())
        return max(MIC_LABEL_MIN_WIDTH, math.ceil(text) + MIC_LABEL_SLACK) + MIC_CHIP_FRAME_WIDTH

    def label_rect(self) -> QRect:
        """The visual box the label is painted in beside the level bars."""
        logical = QRect(MIC_LABEL_X, 0, self.width() - MIC_CHIP_FRAME_WIDTH, self.height())
        return QStyle.visualRect(self.layoutDirection(), self.rect(), logical)

    def bars_rect(self) -> QRect:
        """The visual box occupied by the five level bars."""
        logical = QRect(
            self.width() - MIC_TRAILING_PAD - MIC_BARS_WIDTH,
            0,
            MIC_BARS_WIDTH,
            self.height(),
        )
        return QStyle.visualRect(self.layoutDirection(), self.rect(), logical)

    @property
    def level(self) -> float:
        return self._level

    def set_level(self, level: float) -> None:
        self._level = max(0.0, min(1.0, float(level)))
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setLayoutDirection(self.layoutDirection())
        background = self._p.control_active if self.isChecked() else self._p.control
        painter.setBrush(background)
        painter.setPen(QPen(self._p.border_strong, 1.0))
        painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 18, 18)
        label_rect = self.label_rect()
        painter.setFont(self.font())
        painter.setPen(self._p.control_text if self.isChecked() else self._p.text)
        painter.drawText(label_rect, Qt.AlignmentFlag.AlignCenter, self._label)

        active = self._p.control_text if self.isChecked() else self._p.listening
        painter.setPen(QPen(active, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        baseline = self.height() / 2
        pattern = (0.45, 0.75, 1.0, 0.7, 0.4)
        visible_level = 0.08 if self.isChecked() else max(0.12, self._level)
        logical_label = QRect(
            MIC_LABEL_X,
            0,
            self.width() - MIC_CHIP_FRAME_WIDTH,
            self.height(),
        )
        for index, multiplier in enumerate(pattern):
            height = 3.0 + 11.0 * visible_level * multiplier
            x = logical_label.right() + 1 + MIC_BARS_GAP + index * 4.0
            if self.layoutDirection() is Qt.LayoutDirection.RightToLeft:
                x = self.width() - 1 - x
            painter.drawLine(int(x), int(baseline - height / 2), int(x), int(baseline + height / 2))


class ActionState(str, Enum):
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class ActionChip(QWidget):
    """A compact command label with spinner, check, or cross state."""

    def __init__(
        self,
        command: dict,
        palette: Palette,
        locale: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.command_id = str(command.get("id", ""))
        self.kind = str(command.get("kind", ""))
        self.label = str(command.get("label") or strings.text(locale, "route_act"))
        self.state = ActionState.RUNNING
        self._p = palette
        self._phase = 0
        self._timer = QTimer(self)
        self._timer.setInterval(45)
        self._timer.timeout.connect(self._tick)
        if not theme.reduced_motion():
            self._timer.start()
        self.setFixedHeight(28)
        self.setAccessibleName(strings.format_text(locale, "action_accessible", label=self.label))

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(min(220, self.fontMetrics().horizontalAdvance(self.label) + 42), 28)

    def set_result(self, ok: bool) -> None:
        self.state = ActionState.DONE if ok else ActionState.FAILED
        self._timer.stop()
        self.update()

    def _tick(self) -> None:
        self._phase = (self._phase + 24) % 360
        self.update()

    def _visual_rect(self, logical: QRect) -> QRect:
        return QStyle.visualRect(self.layoutDirection(), self.rect(), logical)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setLayoutDirection(self.layoutDirection())
        painter.setBrush(self._p.control)
        painter.setPen(QPen(self._p.border, 1.0))
        painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 13, 13)
        state_rect = self._visual_rect(
            self.rect().adjusted(8, 8, -self.width() + 20, -8)
        )
        indicator_rect = self._visual_rect(QRect(8, 7, 14, 14))
        center = state_rect.center()
        if self.state is ActionState.RUNNING:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(
                QPen(self._p.acting, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            )
            painter.drawArc(QRectF(indicator_rect), self._phase * 16, 230 * 16)
        elif self.state is ActionState.DONE:
            painter.setPen(
                QPen(
                    self._p.listening,
                    2.0,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                )
            )
            painter.drawLine(center.x() - 4, center.y(), center.x() - 1, center.y() + 3)
            painter.drawLine(center.x() - 1, center.y() + 3, center.x() + 5, center.y() - 4)
        else:
            painter.setPen(
                QPen(self._p.error, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            )
            painter.drawLine(center.x() - 4, center.y() - 4, center.x() + 4, center.y() + 4)
            painter.drawLine(center.x() + 4, center.y() - 4, center.x() - 4, center.y() + 4)
        painter.setPen(self._p.text)
        painter.setFont(font(theme.FONT_SMALL_PX, theme.FONT_WEIGHT))
        text_rect = self._visual_rect(self.rect().adjusted(28, 0, -10, 0))
        rtl = self.layoutDirection() is Qt.LayoutDirection.RightToLeft
        painter.drawText(
            text_rect,
            Qt.AlignmentFlag.AlignVCenter
            | Qt.AlignmentFlag.AlignLeading,
            self.fontMetrics().elidedText(
                self.label,
                Qt.TextElideMode.ElideLeft if rtl else Qt.TextElideMode.ElideRight,
                max(1, self.width() - 38),
            ),
        )


@dataclass
class Exchange:
    request: str
    reply: str
    route: str
    status: str = "streaming"


class ReplyCard(GlassPanel):
    """A streamed response with recent history, action chips, and inline confirm."""

    confirm_answered = Signal(str, str)
    collapsed_line_limit = 4

    def __init__(self, palette: Palette, parent: QWidget | None = None) -> None:
        super().__init__(palette, theme.CARD_RADIUS, parent)
        self.exchanges: deque[Exchange] = deque(maxlen=5)
        self.action_chips: dict[str, ActionChip] = {}
        self.current_response_id = ""
        self.current_route = ""
        self.current_text = ""
        self._locale = strings.DEFAULT_LOCALE
        self.expanded = False
        self.is_streaming = False
        self.confirm: InlineConfirm | None = None
        self.retention_timer = QTimer(self)
        self.retention_timer.setSingleShot(True)
        self.retention_timer.timeout.connect(self.hide)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(strings.text(self._locale, "reply_accessible"))

        self._title = QLabel(strings.PRODUCT_NAME, self)
        self._title.setObjectName("replyTitle")
        self._route = QLabel("", self)
        self._route.setObjectName("replyRoute")
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.addWidget(self._title)
        header.addStretch(1)
        header.addWidget(self._route)

        self._text = FadingLabel(palette, self)
        self._text.setObjectName("replyText")
        self._text.setWordWrap(True)
        self._text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._text.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._chips = QWidget(self)
        self._chips_layout = QHBoxLayout(self._chips)
        self._chips_layout.setContentsMargins(0, 0, 0, 0)
        self._chips_layout.setSpacing(6)
        self._chips_layout.addStretch(1)
        self._confirm_slot = QVBoxLayout()
        self._confirm_slot.setContentsMargins(0, 0, 0, 0)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 22, 28, 24)
        layout.setSpacing(8)
        layout.addLayout(header)
        layout.addWidget(self._text)
        layout.addWidget(self._chips)
        layout.addLayout(self._confirm_slot)
        self._apply_styles()
        self._set_line_limit()
        self.hide()

    def begin(self, response_id: str, route: str, request: str) -> None:
        self.retention_timer.stop()
        self.current_response_id = response_id
        self.current_route = route
        self.current_text = ""
        self.expanded = False
        self.is_streaming = True
        self.exchanges.append(Exchange(request=request, reply="", route=route))
        self._route.setText(self._route_label(route))
        self._clear_actions()
        self.clear_confirm()
        self._refresh_text()
        self.show()

    def append_text(self, delta: str) -> None:
        self.current_text += delta
        if self.exchanges:
            self.exchanges[-1].reply = self.current_text
        self._refresh_text()
        self.show()

    def finish_text(self, text: str) -> None:
        self.current_text = text
        if self.exchanges:
            self.exchanges[-1].reply = text
        self._refresh_text()

    def finish(self, status: str) -> None:
        self.is_streaming = False
        if self.exchanges:
            self.exchanges[-1].status = status
        if status == "failed":
            self._route.setText(strings.text(self._locale, "route_failed"))
        interval = ANSWER_RETENTION_MS if self.current_route == "answer" else DEFAULT_RETENTION_MS
        self.retention_timer.setInterval(interval)
        if not self.expanded and self.confirm is None:
            self.retention_timer.start()

    def set_actions(self, commands: list[dict]) -> None:
        self._clear_actions()
        for command in commands:
            chip = ActionChip(command, self.palette, self._locale, self._chips)
            self.action_chips[chip.command_id] = chip
            self._chips_layout.insertWidget(self._chips_layout.count() - 1, chip)
        self._chips.setVisible(bool(commands))
        self.show()

    def set_results(self, results: list[dict]) -> None:
        for result in results:
            chip = self.action_chips.get(str(result.get("id", "")))
            if chip is not None:
                chip.set_result(bool(result.get("ok")))

    def show_confirm(self, response_id: str, prompt: str, options: list[str]) -> None:
        self.clear_confirm()
        self.retention_timer.stop()
        confirm = InlineConfirm(
            response_id,
            prompt,
            options,
            palette=self.palette,
            locale=self._locale,
            parent=self,
        )
        confirm.answered.connect(self._on_confirm_answered)
        self.confirm = confirm
        self._confirm_slot.addWidget(confirm)
        confirm.show()
        self.show()
        confirm.setFocus(Qt.FocusReason.OtherFocusReason)

    def clear_confirm(self) -> None:
        if self.confirm is None:
            return
        self._confirm_slot.removeWidget(self.confirm)
        self.confirm.deleteLater()
        self.confirm = None

    def reset(self) -> None:
        self.retention_timer.stop()
        self.exchanges.clear()
        self.current_response_id = ""
        self.current_route = ""
        self.current_text = ""
        self.expanded = False
        self.is_streaming = False
        self._clear_actions()
        self.clear_confirm()
        self.hide()

    def set_locale(self, locale: str) -> None:
        self._locale = strings.resolve_locale(locale)
        direction = strings.layout_direction(self._locale)
        self.setLayoutDirection(direction)
        start = Qt.AlignmentFlag.AlignLeading
        self._title.setAlignment(start | Qt.AlignmentFlag.AlignVCenter)
        self._route.setAlignment(start | Qt.AlignmentFlag.AlignVCenter)
        self._text.setAlignment(start | Qt.AlignmentFlag.AlignVCenter)
        self.setAccessibleName(strings.text(self._locale, "reply_accessible"))
        if self.current_route:
            failed = bool(self.exchanges and self.exchanges[-1].status == "failed")
            key = "route_failed" if failed else None
            self._route.setText(
                strings.text(self._locale, key)
                if key is not None
                else self._route_label(self.current_route)
            )
        self._refresh_text()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.confirm is None:
            self._toggle_expanded()
        super().mousePressEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if (
            event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space)
            and self.confirm is None
        ):
            self._toggle_expanded()
            return
        super().keyPressEvent(event)

    def _toggle_expanded(self) -> None:
        self.expanded = not self.expanded
        if self.expanded:
            self.retention_timer.stop()
        elif self.current_response_id:
            self.retention_timer.start()
        self._refresh_text()

    def _on_confirm_answered(self, response_id: str, choice: str) -> None:
        self.confirm_answered.emit(response_id, choice)
        self.clear_confirm()

    def _refresh_text(self) -> None:
        if self.expanded:
            blocks = []
            for exchange in self.exchanges:
                if exchange.request:
                    blocks.append(
                        f'{strings.text(self._locale, "history_you")}: {exchange.request}'
                    )
                if exchange.reply:
                    blocks.append(f"{strings.PRODUCT_NAME}: {exchange.reply}")
            self._text.setText("\n".join(blocks))
        else:
            self._text.setText(self.current_text)
        self._set_line_limit()
        self.updateGeometry()

    def _set_line_limit(self) -> None:
        lines = 14 if self.expanded else self.collapsed_line_limit
        self._text.fade_enabled = not self.expanded
        self._text.setMaximumHeight(self._text.fontMetrics().lineSpacing() * lines + 4)

    def _clear_actions(self) -> None:
        for chip in self.action_chips.values():
            self._chips_layout.removeWidget(chip)
            chip.deleteLater()
        self.action_chips.clear()
        self._chips.hide()

    def _route_label(self, route: str) -> str:
        key = {
            "act": "route_act",
            "answer": "route_answer",
            "ask": "route_ask",
            "show": "route_show",
            "error": "route_error",
        }.get(route, "route_act")
        return strings.text(self._locale, key)

    def _apply_styles(self) -> None:
        p = self.palette
        self.setFont(font(theme.FONT_PX))
        self.setStyleSheet(
            "\n".join(
                [
                    rule("QLabel", f"color: {css(p.text)}", "background: transparent"),
                    rule(
                        "QLabel#replyTitle",
                        f"color: {css(p.text_dim)}",
                        "font-size: 11px",
                        "font-weight: 600",
                    ),
                    rule(
                        "QLabel#replyRoute",
                        f"color: {css(p.text_dim)}",
                        "font-size: 11px",
                    ),
                    rule("QLabel#replyText", "font-size: 13px"),
                ]
            )
        )


class Pill(QWidget):
    """Bottom-centre full-duplex control surface."""

    text_submitted = Signal(str)
    text_edited = Signal()
    cancel_requested = Signal()
    mic_muted_changed = Signal(bool)
    reply_voice_changed = Signal(bool)
    close_requested = Signal()
    confirm_answered = Signal(str, str)

    bar_radius = theme.PILL_RADIUS

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        palette: Palette | None = None,
        window: bool = True,
    ) -> None:
        super().__init__(parent)
        self._p = palette or Palette.system()
        self._window = window
        self._locale = strings.DEFAULT_LOCALE
        self._state = "idle"
        self._last_request = ""
        self._is_collapsed = False
        self._expanded_width = PILL_MAX_WIDTH
        self._reply_was_visible = False
        self._geometry_animation: QVariantAnimation | None = None
        self._animations: list[QVariantAnimation] = []
        if window:
            self.setWindowFlags(
                Qt.WindowType.Tool
                | Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.WindowStaysOnTopHint
            )
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        else:
            self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle(strings.PRODUCT_NAME)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFont(font(theme.FONT_PX))
        self.setMinimumWidth(PILL_MIN_WIDTH)
        self.setMaximumWidth(PILL_MAX_WIDTH)
        self._build()
        self.set_locale(self._locale)
        self._apply_styles()
        self.resize(PILL_MAX_WIDTH, self.sizeHint().height())

    @property
    def state(self) -> str:
        return self._state

    @property
    def is_collapsed(self) -> bool:
        return self._is_collapsed

    @property
    def in_use(self) -> bool:
        """Whether the user is typing, reading a reply, answering a question or pointing here."""
        return (
            self._field.hasFocus()
            or bool(self._field.text())
            or self.reply.isVisible()
            or self.underMouse()
        )

    @property
    def body_rect(self) -> QRect:
        return self._bar.geometry().adjusted(
            theme.PANEL_MARGIN,
            theme.PANEL_MARGIN - 2,
            -theme.PANEL_MARGIN,
            -theme.PANEL_MARGIN,
        )

    def _build(self) -> None:
        self.reply = ReplyCard(self._p, self)
        self.reply.confirm_answered.connect(self.confirm_answered)
        self._bar = GlassPanel(self._p, theme.PILL_RADIUS, self)
        self._bar.setFixedHeight(theme.PILL_HEIGHT + theme.PANEL_MARGIN * 2)
        self._orb = IdleOrb(self._p, self)
        self._orb.activated.connect(lambda: self.expand_from_orb(focus=True))
        self._orb.hide()

        self._mic = MicWaveButton(self._p, self._bar)
        self._mic.clicked.connect(self._mic_clicked)
        self._dot = StatusDot(self._p, self._bar)
        self._status_label = QLabel(strings.text(self._locale, "status_idle"), self._bar)
        self._status_label.setObjectName("status")
        self._status_label.setAccessibleName(
            strings.text(self._locale, "session_state_accessible")
        )
        self._status_label.setFixedWidth(STATUS_LABEL_MIN_WIDTH)
        self._transcript = ElidedLabel("", self._bar)
        self._transcript.setObjectName("transcript")
        self._transcript.setAccessibleName(
            strings.text(self._locale, "live_transcript_accessible")
        )
        self._transcript.setMinimumWidth(TRANSCRIPT_MIN_WIDTH)
        self._transcript.setMaximumWidth(170)
        self._transcript.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        self._field = CommandLineEdit(self._bar)
        self._field.setObjectName("message")
        self._field.setPlaceholderText(strings.text(self._locale, "input_placeholder"))
        self._field.setAccessibleName(strings.text(self._locale, "message_accessible"))
        self._field_full_width = FIELD_MIN_WIDTH
        self._field.setMinimumWidth(FIELD_MIN_WIDTH)
        self._field.setMaximumWidth(FIELD_MAX_WIDTH)
        self._field.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._field.returnPressed.connect(self._submit)
        self._field.textEdited.connect(self.text_edited)
        self._field.cancel_pressed.connect(self.cancel_requested)

        self._voice = QToolButton(self._bar)
        self._voice.setObjectName("iconButton")
        self._voice.setCheckable(True)
        self._voice.setChecked(True)
        self._voice.setFixedSize(36, 36)
        self._voice.setAccessibleName(strings.text(self._locale, "reply_voice"))
        self._voice.setToolTip(strings.text(self._locale, "reply_voice"))
        self._voice.clicked.connect(self._voice_clicked)

        self._close = QToolButton(self._bar)
        self._close.setObjectName("iconButton")
        self._close.setFixedSize(36, 36)
        self._close.setAccessibleName(strings.text(self._locale, "close_localdive"))
        self._close.setToolTip(strings.text(self._locale, "close"))
        self._close.clicked.connect(self.close_requested)
        self._close.setIcon(
            tinted_standard_icon(self, QStyle.StandardPixmap.SP_DialogCloseButton, self._p.text)
        )
        self._update_voice_icon()

        bar_layout = QHBoxLayout(self._bar)
        bar_layout.setContentsMargins(22, 16, 22, 14)
        bar_layout.setSpacing(7)
        bar_layout.addWidget(self._mic)
        bar_layout.addWidget(self._dot)
        bar_layout.addWidget(self._status_label)
        bar_layout.addWidget(self._transcript, 1)
        bar_layout.addWidget(self._field, 2)
        bar_layout.addWidget(self._voice)
        bar_layout.addWidget(self._close)
        self._bar_layout = bar_layout

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.addWidget(self.reply)
        layout.addWidget(self._bar)
        layout.addWidget(self._orb, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.setTabOrder(self._mic, self._field)
        self.setTabOrder(self._field, self._voice)
        self.setTabOrder(self._voice, self._close)

    def set_session_state(
        self,
        *,
        listening: bool,
        speaking: bool,
        acting: bool,
        mic_muted: bool,
        reply_voice: bool,
    ) -> None:
        self._mic.setChecked(mic_muted)
        self._voice.setChecked(reply_voice)
        self._update_voice_icon()
        if speaking:
            self.set_state("speaking")
        elif acting:
            self.set_state("acting")
        elif listening and not mic_muted:
            self.set_state("listening")
        else:
            self.set_state("idle")

    def set_locale(self, locale: str) -> None:
        """Show the localized UI strings for one supported system locale."""
        self._locale = strings.resolve_locale(locale)
        direction = strings.layout_direction(self._locale)
        self.setLayoutDirection(direction)
        start = Qt.AlignmentFlag.AlignLeading
        self._status_label.setAlignment(start | Qt.AlignmentFlag.AlignVCenter)
        self._transcript.setAlignment(start | Qt.AlignmentFlag.AlignVCenter)
        self._field.setAlignment(start)
        self._mic.set_label(strings.text(self._locale, "mic"))
        # The transcript elides, so it is the control that gives up width for a longer label.
        longer = self._mic.width() - self._mic.width_for(strings.mic_label(strings.DEFAULT_LOCALE))
        self._transcript.setMinimumWidth(max(0, TRANSCRIPT_MIN_WIDTH - longer))
        status_width = max(
            self._status_label.fontMetrics().horizontalAdvance(
                strings.text(self._locale, f"status_{status.value}")
            )
            for status in Status
        )
        self._status_label.setFixedWidth(max(STATUS_LABEL_MIN_WIDTH, status_width + 4))
        self._status_label.setAccessibleName(
            strings.text(self._locale, "session_state_accessible")
        )
        self._transcript.setAccessibleName(
            strings.text(self._locale, "live_transcript_accessible")
        )
        self._field.setPlaceholderText(strings.text(self._locale, "input_placeholder"))
        self._field.setAccessibleName(strings.text(self._locale, "message_accessible"))
        self._field_full_width = min(
            FIELD_MAX_WIDTH,
            max(
                FIELD_MIN_WIDTH,
                self._field.fontMetrics().horizontalAdvance(self._field.placeholderText())
                + FIELD_TEXT_PADDING,
            ),
        )
        self._voice.setAccessibleName(strings.text(self._locale, "reply_voice"))
        self._voice.setToolTip(strings.text(self._locale, "reply_voice"))
        self._close.setAccessibleName(strings.text(self._locale, "close_localdive"))
        self._close.setToolTip(strings.text(self._locale, "close"))
        self._orb.setAccessibleName(strings.text(self._locale, "show_localdive"))
        self._orb.setToolTip(strings.text(self._locale, "show_localdive"))
        self.reply.set_locale(self._locale)
        self._sync_mic_copy()
        self.set_state(self._state)
        self._update_responsive_controls(self.width())

    def set_state(self, state: str) -> None:
        if state not in {status.value for status in Status}:
            state = "thinking"
        self._state = state
        status = Status(state)
        self._status_label.setText(strings.text(self._locale, f"status_{status.value}"))
        color = self._p.for_status(status)
        self._dot.set_color(color)
        self._orb.set_state_color(color)

    def set_audio_level(self, rms: float) -> None:
        self._mic.set_level(rms)
        self._orb.set_level(rms)

    def set_transcript(self, text: str, *, final: bool) -> None:
        if text:
            self.expand_from_orb()
        self._transcript.setText(text)
        self._transcript.setToolTip(text)
        self._transcript.setProperty("partial", not final)
        self._transcript.style().unpolish(self._transcript)
        self._transcript.style().polish(self._transcript)
        if final:
            self._last_request = text

    def begin_response(self, response_id: str, route: str) -> None:
        self.expand_from_orb()
        self.reply.begin(response_id, route, self._last_request)
        self.set_state("thinking")
        self.adjust_for_content()

    def append_response_text(self, delta: str) -> None:
        self.reply.append_text(delta)
        self.adjust_for_content()

    def finish_response_text(self, text: str) -> None:
        self.reply.finish_text(text)
        self.adjust_for_content()

    def finish_response(self, status: str) -> None:
        self.reply.finish(status)
        if status == "failed":
            self.set_state("error")
        self.adjust_for_content()

    def set_actions(self, commands: list[dict]) -> None:
        self.expand_from_orb()
        self.reply.set_actions(commands)
        self.set_state("acting")
        self.adjust_for_content()

    def set_action_results(self, results: list[dict]) -> None:
        self.reply.set_results(results)

    def show_confirm(self, response_id: str, prompt: str, options: list[str]) -> None:
        self.expand_from_orb()
        self.reply.show_confirm(response_id, prompt, options)
        self.adjust_for_content()

    def focus_text(self) -> None:
        self.expand_from_orb()
        self.show()
        self.raise_()
        self.activateWindow()
        self._field.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self._field.selectAll()

    def place(self, screen: QScreen, margin: int = 28) -> None:
        if hasattr(screen, "availableGeometry"):
            geometry = screen.availableGeometry()
        else:
            geometry = screen.geometry()
        width = min(PILL_MAX_WIDTH, max(1, geometry.width() - 24))
        self.resize(width, self.height())
        self.adjust_for_content()
        self.move(
            geometry.x() + (geometry.width() - self.width()) // 2,
            geometry.y() + geometry.height() - self.height() - margin,
        )

    def adjust_for_content(self) -> None:
        if self._is_collapsed:
            return
        reply_layout = self.reply.layout()
        if reply_layout is not None:
            reply_layout.activate()
        self.layout().activate()
        reply_height = self.reply.sizeHint().height() if self.reply.isVisible() else 0
        spacing = self.layout().spacing() if self.reply.isVisible() else 0
        target = self._bar.height() + reply_height + spacing
        self.resize(self.width(), max(self._bar.height(), target))

    def collapse_to_orb(self) -> None:
        if self._is_collapsed or not self.isVisible():
            return
        self._is_collapsed = True
        self._expanded_width = max(PILL_MIN_WIDTH, self.width())
        self._reply_was_visible = self.reply.isVisible()
        center_x = self.geometry().center().x()
        bottom = self.geometry().bottom()
        self.reply.hide()
        self._bar.hide()
        self._orb.show()
        self.setMinimumWidth(ORB_SIZE)
        self.setMaximumWidth(ORB_SIZE)
        target = QRect(center_x - ORB_SIZE // 2, bottom - ORB_SIZE + 1, ORB_SIZE, ORB_SIZE)
        self._set_geometry(target)

    def expand_from_orb(self, *, focus: bool = False) -> None:
        if not self._is_collapsed:
            if focus:
                self._focus_field()
            return
        center_x = self.geometry().center().x()
        bottom = self.geometry().bottom()
        self._is_collapsed = False
        self.setMinimumWidth(PILL_MIN_WIDTH)
        self.setMaximumWidth(PILL_MAX_WIDTH)
        self._orb.hide()
        self._bar.show()
        restore_reply = self._reply_was_visible and (
            self.reply.is_streaming
            or self.reply.retention_timer.isActive()
            or self.reply.confirm is not None
        )
        self.reply.setVisible(restore_reply)
        reply_layout = self.reply.layout()
        if reply_layout is not None:
            reply_layout.activate()
        self.layout().activate()
        reply_height = self.reply.sizeHint().height() if restore_reply else 0
        spacing = self.layout().spacing() if restore_reply else 0
        target_height = self._bar.height() + reply_height + spacing
        target = QRect(
            center_x - self._expanded_width // 2,
            bottom - target_height + 1,
            self._expanded_width,
            target_height,
        )
        self._set_geometry(target)
        if focus:
            QTimer.singleShot(0, self, self._focus_field)

    def _focus_field(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
        self._field.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self._field.selectAll()

    def _set_geometry(self, target: QRect) -> None:
        if self._geometry_animation is not None:
            self._geometry_animation.stop()
            self._geometry_animation.deleteLater()
            self._geometry_animation = None
        if theme.reduced_motion() or not self._window:
            self.setGeometry(target)
            return
        animation = QVariantAnimation(self)
        animation.setStartValue(self.geometry())
        animation.setEndValue(target)
        animation.setDuration(theme.motion_duration())
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.valueChanged.connect(lambda value: self.setGeometry(value))
        animation.finished.connect(lambda: setattr(self, "_geometry_animation", None))
        animation.finished.connect(animation.deleteLater)
        self._geometry_animation = animation
        animation.start()

    def show_pill(self) -> None:
        if not self._window or theme.reduced_motion():
            self.show()
            return
        self.setWindowOpacity(0.0)
        self.show()
        animation = QVariantAnimation(self)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setDuration(theme.motion_duration())
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.valueChanged.connect(lambda value: self.setWindowOpacity(float(value)))
        self._run(animation)

    def hide_pill(self) -> None:
        self.hide()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._update_responsive_controls(self.width())

    def _update_responsive_controls(self, width: int) -> None:
        wide = width >= 620
        self._status_label.setVisible(wide)
        self._transcript.setMaximumWidth(170 if wide else 90)
        self._field.setMinimumWidth(self._field_full_width if wide else FIELD_MIN_WIDTH)

    def _submit(self) -> None:
        text = self._field.text().strip()
        if not text:
            return
        self._field.clear()
        self.set_transcript(text, final=True)
        self.text_submitted.emit(text)

    def _mic_clicked(self, checked: bool) -> None:
        self._sync_mic_copy()
        self.mic_muted_changed.emit(checked)

    def _sync_mic_copy(self) -> None:
        key = "unmute_microphone" if self._mic.isChecked() else "mute_microphone"
        value = strings.text(self._locale, key)
        self._mic.setAccessibleName(value)
        self._mic.setToolTip(value)

    def _voice_clicked(self, checked: bool) -> None:
        self._update_voice_icon()
        self.reply_voice_changed.emit(checked)

    def _update_voice_icon(self) -> None:
        icon = (
            QStyle.StandardPixmap.SP_MediaVolume
            if self._voice.isChecked()
            else QStyle.StandardPixmap.SP_MediaVolumeMuted
        )
        color = self._p.control_text if self._voice.isChecked() else self._p.text
        self._voice.setIcon(tinted_standard_icon(self, icon, color))

    def _apply_styles(self) -> None:
        p = self._p
        theme.placeholder_color(self._field, p.text_dim)
        self.setStyleSheet(
            "\n".join(
                [
                    rule("QLabel", f"color: {css(p.text)}", "background: transparent"),
                    rule("QLabel#status", "font-weight: 600"),
                    rule("QLabel#transcript", f"color: {css(p.text)}"),
                    rule("QLabel#transcript[partial=true]", f"color: {css(p.text_dim)}"),
                    rule(
                        "QLineEdit#message",
                        f"color: {css(p.text)}",
                        f"background: {css(p.field)}",
                        f"border: 1px solid {css(p.border)}",
                        f"border-radius: {theme.CONTROL_RADIUS}px",
                        "padding: 8px 12px",
                        f"selection-background-color: {css(p.accent)}",
                    ),
                    rule("QLineEdit#message:focus", f"border-color: {css(p.accent)}"),
                    rule(
                        "QToolButton#iconButton",
                        f"background: {css(p.control)}",
                        f"border: 1px solid {css(p.border)}",
                        "border-radius: 17px",
                        "padding: 7px",
                    ),
                    rule("QToolButton#iconButton:hover", f"background: {css(p.control_hover)}"),
                    rule(
                        "QToolButton#iconButton:checked",
                        f"background: {css(p.control_active)}",
                    ),
                    rule("QToolButton#iconButton:focus", f"border-color: {css(p.accent)}"),
                ]
            )
        )

    def _run(self, animation: QVariantAnimation) -> None:
        self._animations = [
            item for item in self._animations if item.state() == QVariantAnimation.State.Running
        ]
        self._animations.append(animation)
        animation.finished.connect(lambda: self._animations.remove(animation))
        animation.finished.connect(animation.deleteLater)
        animation.start()
