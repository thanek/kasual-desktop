"""A clear sheet over a widget that keeps the pointer off it."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget


class PointerShield(QWidget):
    def __init__(self, shielded: QWidget) -> None:
        super().__init__(shielded)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setGeometry(shielded.rect())
        self.raise_()
        self.show()

    def mousePressEvent(self, event) -> None:
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        event.accept()

    def mouseDoubleClickEvent(self, event) -> None:
        event.accept()
