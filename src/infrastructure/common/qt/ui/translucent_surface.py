"""Repainting a translucent top-level surface without its translucency building up."""

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QPainter
from PyQt6.QtWidgets import QWidget


def wipe_before_repaint(surface: QWidget, area: QRect) -> None:
    painter = QPainter(surface)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
    painter.fillRect(area, Qt.GlobalColor.transparent)
