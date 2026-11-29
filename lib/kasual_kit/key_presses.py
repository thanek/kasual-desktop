"""Key presses an app makes to itself, delivered straight to its focused widget."""

from __future__ import annotations

from enum import Enum

from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtWidgets import QApplication, QWidget


class Key(Enum):
    ENTER     = (Qt.Key.Key_Return, "\r")
    ESCAPE    = (Qt.Key.Key_Escape, "\x1b")
    LEFT      = (Qt.Key.Key_Left, "")
    RIGHT     = (Qt.Key.Key_Right, "")
    UP        = (Qt.Key.Key_Up, "")
    DOWN      = (Qt.Key.Key_Down, "")
    PAGE_UP   = (Qt.Key.Key_PageUp, "")
    PAGE_DOWN = (Qt.Key.Key_PageDown, "")
    H         = (Qt.Key.Key_H, "h")
    S         = (Qt.Key.Key_S, "s")
    R         = (Qt.Key.Key_R, "r")
    MINUS     = (Qt.Key.Key_Minus, "-")
    EQUAL     = (Qt.Key.Key_Equal, "=")

    def __init__(self, qt_key: Qt.Key, text: str) -> None:
        self.qt_key = qt_key
        self.text = text


def press(key: Key, window: QWidget) -> None:
    receiver = QApplication.focusWidget() or QApplication.activeWindow() or window
    for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        QApplication.sendEvent(receiver, QKeyEvent(kind, key.qt_key, Qt.KeyboardModifier.NoModifier, key.text))
