import os
from collections.abc import Callable

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

BUTTON = (640, 60, 740, 100)
"""Global rectangle of the blue button painted by the backdrop."""


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    yield app


@pytest.fixture
def pump() -> Callable[[float], None]:
    """Process Qt events for a while, the way a running event loop would."""

    def run(seconds: float = 0.3) -> None:
        QTest.qWait(int(seconds * 1000))

    return run


class Backdrop(QWidget):
    """A stand-in for the desktop: gradient, a white window with text lines and a blue button."""

    def __init__(self, parent: QWidget | None = None, size: tuple[int, int] = (800, 240)) -> None:
        super().__init__(parent)
        self.setFixedSize(*size)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        gradient = QLinearGradient(0, 0, self.width(), self.height())
        gradient.setColorAt(0.0, QColor("#1F2A44"))
        gradient.setColorAt(1.0, QColor("#0F3D3E"))
        painter.fillRect(self.rect(), gradient)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(250, 250, 252))
        painter.drawRoundedRect(QRectF(40, 24, 720, 150), 10, 10)
        painter.setBrush(QColor(228, 231, 236))
        painter.drawRoundedRect(QRectF(60, 44, 320, 14), 4, 4)
        painter.drawRoundedRect(QRectF(60, 70, 240, 14), 4, 4)
        painter.drawRoundedRect(QRectF(60, 96, 280, 14), 4, 4)
        painter.setPen(QPen(QColor(200, 204, 210), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QRectF(440, 60, 180, 36), 6, 6)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(29, 78, 216))
        painter.drawRoundedRect(QRectF(*[float(value) for value in BUTTON]), 8, 8)
        painter.setBrush(QColor(255, 255, 255))
        painter.drawEllipse(QPointF(390, 140), 12, 12)
        painter.end()


@pytest.fixture
def backdrop(qapp: QApplication) -> Backdrop:
    widget = Backdrop()
    widget.show()
    return widget
