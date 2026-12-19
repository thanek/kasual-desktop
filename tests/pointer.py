from PyQt6.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt6.QtGui import QCursor, QEnterEvent, QMouseEvent
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.hover import watch_pointer_motion


def pointer_at(widget: QWidget, x: float, y: float) -> None:
    window = widget.window()
    window.winId()
    handle = window.windowHandle()
    local = QPointF(x, y)
    watch_pointer_motion().eventFilter(handle, QMouseEvent(
        QEvent.Type.MouseMove, local, handle.mapToGlobal(local), Qt.MouseButton.NoButton,
        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))


def enter(widget, at=QPoint(500, 500), resting_at=None):
    resting_at = QCursor.pos() if resting_at is None else resting_at
    pointer_at(widget, resting_at.x(), resting_at.y())
    pointer_at(widget, at.x(), at.y())
    pos = QPointF(at)
    widget.enterEvent(QEnterEvent(pos, pos, pos))
