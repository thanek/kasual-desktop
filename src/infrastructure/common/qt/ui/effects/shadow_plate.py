"""The shadow of a panel at rest, drawn beneath it instead of by an effect on the panel."""

import math

from PyQt6.QtCore import QEvent, QObject, Qt
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.effects.cast_shadow import CastShadow

_FOLLOWED = (QEvent.Type.Move, QEvent.Type.Resize)


class ShadowPlate(QWidget):
    def __init__(self, panel: QWidget, shadow: CastShadow) -> None:
        super().__init__(panel.parentWidget())
        self._panel = panel
        self._shadow = shadow
        self._margin = math.ceil(shadow.reach)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hide()
        panel.installEventFilter(self)

    def show_under_panel(self) -> None:
        self._follow_panel()
        self.stackUnder(self._panel)
        self.show()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() in _FOLLOWED:
            self._follow_panel()
        return False

    def _follow_panel(self) -> None:
        self.setGeometry(self._panel.geometry().adjusted(
            -self._margin, -self._margin, self._margin, self._margin))

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.translate(self._margin, self._margin)
        self._shadow.paint(painter, self._panel.size(), self._panel.grab)
