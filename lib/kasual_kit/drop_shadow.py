"""A drop shadow that holds at every screen scale; Qt's own is drawn wrong below 1."""

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QPainter, QPixmap
from PyQt6.QtWidgets import QGraphicsDropShadowEffect, QGraphicsEffect

from kasual_kit.blur import blurred

DROP_SHADOW_RADIUS_PER_BLUR = 3.5


def shadow_cast_by(caster: QPixmap, color: QColor, blur: float) -> QPixmap:
    ratio = caster.devicePixelRatio()
    margin = round(blur * ratio)
    canvas = QPixmap(caster.width() + 2 * margin, caster.height() + 2 * margin)
    canvas.fill(Qt.GlobalColor.transparent)
    painter = QPainter(canvas)
    painter.drawPixmap(canvas.rect().adjusted(margin, margin, -margin, -margin), caster)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    painter.fillRect(canvas.rect(), color)
    painter.end()
    soft = blurred(canvas, blur * ratio / DROP_SHADOW_RADIUS_PER_BLUR)
    soft.setDevicePixelRatio(ratio)
    return soft


class DropShadow(QGraphicsDropShadowEffect):
    def draw(self, painter: QPainter) -> None:
        caster, corner = self.sourcePixmap(Qt.CoordinateSystem.LogicalCoordinates,
                                           QGraphicsEffect.PixmapPadMode.NoPad)
        if caster.isNull():
            return
        blur = self.blurRadius()
        shadow = shadow_cast_by(caster, self.color(), blur)
        painter.drawPixmap(QPointF(corner) + self.offset() - QPointF(blur, blur), shadow)
        painter.drawPixmap(corner, caster)
