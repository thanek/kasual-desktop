"""Rims of light around glass buttons, painted as one smooth stroke where a style sheet's border breaks per side."""

import math

from PyQt6.QtCore import QEvent, QObject, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QConicalGradient, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.theme import RimLight

_PROPERTY = "glassRim"
_WIDTH_PX = 1.5
_INSET_PX = 1.0


class _RimPainter(QObject):
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() != QEvent.Type.Paint:
            return False
        lit = watched.property(_PROPERTY)
        if not lit:
            return False
        watched.event(event)
        _paint(watched, *lit)
        return True


_painter: _RimPainter | None = None


def light(widget: QWidget, rim: RimLight | None, radius: int) -> None:
    global _painter
    if rim is None and not widget.property(_PROPERTY):
        return
    if _painter is None:
        _painter = _RimPainter()
    widget.installEventFilter(_painter)
    widget.setProperty(_PROPERTY, (rim, radius) if rim else None)
    widget.update()


def _paint(widget: QWidget, rim: RimLight, radius: int) -> None:
    painter = QPainter(widget)
    stroke(painter, QRectF(widget.rect()), rim, radius)
    painter.end()


def stroke(painter: QPainter, area: QRectF, rim: RimLight, radius: float) -> None:
    bounds = area.adjusted(_INSET_PX, _INSET_PX, -_INSET_PX, -_INSET_PX)
    corner = min(radius - _INSET_PX, bounds.height() / 2, bounds.width() / 2)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QBrush(_sweep(bounds, rim)), _WIDTH_PX))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(bounds, corner, corner)
    painter.restore()


def _sweep(bounds: QRectF, rim: RimLight) -> QConicalGradient:
    towards_corner = math.degrees(math.atan2(bounds.height(), bounds.width())) / 360
    between = (rim.shaded + rim.counterlit) // 2
    gradient = QConicalGradient(bounds.center(), 0)
    for at, alpha in ((0.0, between),
                      (towards_corner, rim.shaded),
                      (0.5 - towards_corner, rim.lit),
                      (0.5 + towards_corner, rim.shaded),
                      (1.0 - towards_corner, rim.counterlit),
                      (1.0, between)):
        gradient.setColorAt(at, QColor(255, 255, 255, alpha))
    return gradient
