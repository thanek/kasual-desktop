"""The shadow of a drop-shadow effect, kept as a picture so another effect can carry it along."""

from collections.abc import Callable

from PyQt6.QtCore import QPointF, QSize, Qt
from PyQt6.QtGui import QColor, QPainter, QPixmap
from PyQt6.QtWidgets import QGraphicsDropShadowEffect

from infrastructure.common.qt.ui.blur import DROP_SHADOW_RADIUS_PER_BLUR, blurred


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
            self._picture = self._silhouette(caster())
        painter.drawPixmap(self._offset - QPointF(self._blur, self._blur), self._picture)

    def _silhouette(self, caster: QPixmap) -> QPixmap:
        ratio = caster.devicePixelRatio()
        margin = round(self._blur * ratio)
        canvas = QPixmap(caster.width() + 2 * margin, caster.height() + 2 * margin)
        canvas.fill(Qt.GlobalColor.transparent)
        painter = QPainter(canvas)
        painter.drawPixmap(canvas.rect().adjusted(margin, margin, -margin, -margin), caster)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(canvas.rect(), self._color)
        painter.end()
        soft = blurred(canvas, self._blur * ratio / DROP_SHADOW_RADIUS_PER_BLUR)
        soft.setDevicePixelRatio(ratio)
        return soft
