"""Hides the mouse pointer after a spell of inactivity and brings it back on the
next movement, so a gamepad-driven session shows no idle cursor."""

from PyQt6.QtCore import QObject, Qt
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import QApplication

from infrastructure.common.qt.pointer_idleness import PointerIdleness


class CursorAutoHide(QObject):
    def __init__(self, app: QApplication) -> None:
        super().__init__(app)
        self._idleness = PointerIdleness(
            self,
            on_rest=lambda: QApplication.setOverrideCursor(QCursor(Qt.CursorShape.BlankCursor)),
            on_move=QApplication.restoreOverrideCursor,
        )
        self._idleness.start()
