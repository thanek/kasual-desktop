from unittest.mock import patch

from PyQt6.QtCore import QPoint, QPointF
from PyQt6.QtGui import QEnterEvent


def enter(widget, at=QPoint(500, 500)):
    pos = QPointF(at)
    with patch("infrastructure.common.qt.ui.hover.QCursor.pos", return_value=at):
        widget.enterEvent(QEnterEvent(pos, pos, pos))
