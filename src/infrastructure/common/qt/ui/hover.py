from collections.abc import Callable

from PyQt6.QtCore import QPoint, pyqtSignal
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QWidget


class HoverReporting:
    """Emits ``hovered`` on real pointer entries only — an enter at the position
    latched by the last leave is Qt mapping the widget under a parked cursor.

    Mix in before the QWidget base: PyQt dispatches virtual events to class
    methods only.
    """

    hovered = pyqtSignal()

    _pos_at_leave: QPoint | None = None

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        synthetic = event.globalPosition().toPoint() == self._pos_at_leave
        self._pos_at_leave = None
        if not synthetic:
            self.hovered.emit()

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self._pos_at_leave = QCursor.pos()


def bind_hover(widget: QWidget, on_enter: Callable[[], None]) -> None:
    def enter(event) -> None:
        type(widget).enterEvent(widget, event)
        on_enter()
    widget.enterEvent = enter


class ParkedCursorGate:
    def __init__(self) -> None:
        self._blocked = False
        self._parked_at: QPoint | None = None

    def block_until_moved(self) -> None:
        self._blocked = True
        self._parked_at = None

    def park_here(self) -> None:
        self._blocked = True
        self._parked_at = QCursor.pos()

    def lets_through(self) -> bool:
        if not self._blocked:
            return True
        pos = QCursor.pos()
        if self._parked_at is None:
            self._parked_at = pos
            return False
        if pos == self._parked_at:
            return False
        self._blocked = False
        self._parked_at = None
        return True
