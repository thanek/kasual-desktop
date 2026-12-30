"""The name of the open file, shown for a moment at the top of the screen."""

from PyQt6.QtCore import QObject, QRect, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QPainter

from kasual_kit.corners import kasual_desktop_corners

_SHOWN_FOR_MS = 3000
_BACKGROUND = QColor(0, 0, 0, 170)
_FOREGROUND = QColor(236, 239, 244)
_FONT_PT = 15
_PAD_X = 28
_PAD_Y = 12
_TOP_MARGIN = 12


class ScreenTitle(QObject):
    changed = pyqtSignal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._text = ""
        self._visible = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(_SHOWN_FOR_MS)
        self._timer.timeout.connect(self._hide)

    def show(self, text: str) -> None:
        self._text = text
        self.show_again()

    def show_again(self) -> None:
        self._visible = True
        self._timer.start()
        self.changed.emit()

    def _hide(self) -> None:
        self._visible = False
        self.changed.emit()

    def paint(self, painter: QPainter, screen_width: int) -> None:
        if not self._visible or not self._text:
            return
        font = QFont()
        font.setPointSize(_FONT_PT)
        metrics = QFontMetrics(font)
        width = metrics.horizontalAdvance(self._text) + 2 * _PAD_X
        height = metrics.height() + 2 * _PAD_Y
        box = QRect((screen_width - width) // 2, _TOP_MARGIN, width, height)
        radius = kasual_desktop_corners().control(height)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(_BACKGROUND)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(box, radius, radius)
        painter.setFont(font)
        painter.setPen(_FOREGROUND)
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, self._text)
