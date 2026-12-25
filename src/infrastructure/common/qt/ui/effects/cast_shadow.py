"""The shadow of a drop-shadow effect, kept as a picture so another effect can carry it along."""

from collections.abc import Callable

from PyQt6.QtCore import QPointF, QSize
from PyQt6.QtGui import QColor, QPainter, QPixmap
from PyQt6.QtWidgets import QGraphicsDropShadowEffect

from kasual_kit.drop_shadow import shadow_cast_by


class CastShadow:
    def __init__(self, effect: QGraphicsDropShadowEffect) -> None:
        self._offset = effect.offset()
        self._color = QColor(effect.color())
        self._blur = effect.blurRadius()
        self._of: tuple | None = None
        self._picture = QPixmap()

    @property
    def reach(self) -> float:
        return self._blur + max(abs(self._offset.x()), abs(self._offset.y()))

    def paint(self, painter: QPainter, size: QSize, caster: Callable[[], QPixmap]) -> None:
        caster_key = (size, painter.device().devicePixelRatio())
        if caster_key != self._of:
            self._of = caster_key
            self._picture = shadow_cast_by(caster(), self._color, self._blur)
        painter.drawPixmap(self._offset - QPointF(self._blur, self._blur), self._picture)
