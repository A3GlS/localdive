"""Confirm card for risky actions: Enter allows, Escape denies, a timeout denies."""

from __future__ import annotations

import re

from PySide6.QtCore import QEventLoop, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QGuiApplication, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from localdive.overlay import theme
from localdive.overlay.pill import css, rule
from localdive.overlay.theme import CARD_RADIUS, FONT_PX, Palette, font

DEFAULT_TIMEOUT = 15.0
TICK_MS = 100
MAX_PROMPT_WIDTH = 360

YES_WORDS = frozenset({"yes", "yeah", "yep", "sure", "allow", "ok", "okay", "y", "go", "ahead"})
NO_WORDS = frozenset({"no", "nope", "deny", "cancel", "n", "stop", "don't", "dont"})

_MARGIN_X = 20
_MARGIN_TOP = 10
_MARGIN_BOTTOM = 20


def spoken_answer(text: str) -> bool | None:
    """True for "yes", False for "no", None when the text answers nothing."""
    for word in re.findall(r"[a-z']+", text.lower()):
        if word in YES_WORDS:
            return True
        if word in NO_WORDS:
            return False
    return None


class ConfirmCard(QWidget):
    """A small centred card. Emits ``finished`` exactly once with the decision."""

    finished = Signal(bool)

    def __init__(
        self,
        prompt: str,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        palette: Palette | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._p = palette if palette is not None else Palette()
        self.prompt = prompt
        self.timeout = timeout
        self.resolved = False
        self.result: bool | None = None
        self._remaining = timeout

        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self.setWindowTitle("localdive-confirm")
        self.setObjectName("confirm")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFont(font(FONT_PX))

        self._label = QLabel(prompt, self)
        self._label.setWordWrap(True)
        self._label.setMaximumWidth(MAX_PROMPT_WIDTH)
        self._label.setAccessibleName("Confirmation request")
        self._deny = QPushButton("Deny (Esc)", self)
        self._allow = QPushButton("Allow (Enter)", self)
        self._deny.setObjectName("deny")
        self._allow.setObjectName("allow")
        self._allow.setDefault(True)
        self._deny.clicked.connect(self.deny)
        self._allow.clicked.connect(self.allow)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addStretch(1)
        buttons.addWidget(self._deny)
        buttons.addWidget(self._allow)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(_MARGIN_X, _MARGIN_TOP, _MARGIN_X, _MARGIN_BOTTOM)
        layout.setSpacing(12)
        layout.addWidget(self._label)
        layout.addLayout(buttons)

        self._timer = QTimer(self)
        self._timer.setInterval(TICK_MS)
        self._timer.timeout.connect(self._tick)
        self._apply_stylesheet()
        self.adjustSize()

    @property
    def remaining(self) -> float:
        return self._remaining

    def show_card(self) -> None:
        """Centre on the screen under the cursor, then take keyboard focus."""
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        self.adjustSize()
        if screen is not None:
            geo = screen.geometry()
            self.move(
                geo.x() + (geo.width() - self.width()) // 2,
                geo.y() + (geo.height() - self.height()) // 3,
            )
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus()
        if self.timeout > 0:
            self._timer.start()
        else:
            self._remaining = 0.0

    def allow(self) -> None:
        self._finish(True)

    def deny(self) -> None:
        self._finish(False)

    def answer(self, text: str) -> bool:
        """Resolve from a spoken or typed answer. Returns False when the text is no answer."""
        verdict = spoken_answer(text)
        if verdict is None:
            return False
        self._finish(verdict)
        return True

    # ---------------------------------------------------------------- internals

    def _finish(self, result: bool) -> None:
        if self.resolved:
            return
        self.resolved = True
        self.result = result
        self._timer.stop()
        self.hide()
        self.finished.emit(result)

    def _tick(self) -> None:
        self._remaining = max(0.0, self._remaining - TICK_MS / 1000.0)
        self.update()
        if self._remaining <= 0:
            self.deny()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if self.resolved:
            return
        key = event.key()
        if key in (Qt.Key.Key_Enter, Qt.Key.Key_Return):
            self.allow()
        elif key == Qt.Key.Key_Escape:
            self.deny()
        elif event.text() and self.answer(event.text()):
            return
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event) -> None:  # noqa: N802
        if not self.resolved:
            self._finish(False)
        super().closeEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        body = QRect(
            _MARGIN_X,
            _MARGIN_TOP,
            self.width() - 2 * _MARGIN_X,
            self.height() - _MARGIN_TOP - _MARGIN_BOTTOM,
        )
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        theme.draw_shadow(painter, body, CARD_RADIUS)
        theme.draw_glass(painter, body, CARD_RADIUS, self._p.bg, self._p.border)
        if self.timeout > 0:
            ratio = max(0.0, min(1.0, self._remaining / self.timeout))
            bar = QRectF(body.left() + 2.0, body.bottom() - 4.0, (body.width() - 4.0) * ratio, 3.0)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self._p.accent if ratio > 0.25 else self._p.acting)
            painter.drawRoundedRect(bar, 1.5, 1.5)

    def _apply_stylesheet(self) -> None:
        p = self._p
        text = p.text.name()
        self.setStyleSheet(
            "\n".join(
                [
                    rule("QLabel", f"color: {text}", "background: transparent"),
                    rule(
                        "QPushButton#allow",
                        f"background: {p.accent.name()}",
                        "color: #0B1220",
                        "font-weight: 600",
                    ),
                    rule("QPushButton#allow:hover", f"background: {p.listening.name()}"),
                    rule("QPushButton#deny", f"background: {css(p.segment_bg)}", f"color: {text}"),
                    rule("QPushButton#deny:hover", f"background: {css(p.segment_active)}"),
                    rule("QPushButton#deny", f"border: 1px solid {css(p.border)}"),
                    rule("QPushButton#allow", "border: 1px solid transparent"),
                    rule(
                        "QPushButton",
                        f"border-radius: {theme.CONTROL_RADIUS}px",
                        "padding: 6px 14px",
                    ),
                    rule("QPushButton:focus", f"border: 1px solid {text}"),
                ]
            )
        )


def ask_confirm(
    prompt: str, *, timeout: float = DEFAULT_TIMEOUT, parent: QWidget | None = None
) -> bool:
    """Show the card and block the GUI thread until it is answered. Deny on timeout."""
    card = ConfirmCard(prompt, timeout=timeout, parent=parent)
    outcome: list[bool] = []
    card.finished.connect(outcome.append)
    card.show_card()
    if not card.resolved:
        loop = QEventLoop()
        card.finished.connect(loop.quit)
        loop.exec()
    card.deleteLater()
    return bool(outcome and outcome[0])
