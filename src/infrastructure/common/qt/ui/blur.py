"""Gaussian blur of a picture, done cheaply on a downscaled copy."""

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QImage, QPainter, QPixmap
from PyQt6.QtWidgets import QGraphicsBlurEffect, QGraphicsPixmapItem, QGraphicsScene

_BLUR_DOWNSCALE = 4
DROP_SHADOW_RADIUS_PER_BLUR = 3.5


def blurred(sharp: QPixmap, radius: float) -> QPixmap:
    if sharp.isNull() or radius <= 0:
        return sharp
    small = sharp.scaled(sharp.size() / _BLUR_DOWNSCALE, Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
    effect = QGraphicsBlurEffect()
    effect.setBlurRadius(radius * 2 / _BLUR_DOWNSCALE)
    effect.setBlurHints(QGraphicsBlurEffect.BlurHint.QualityHint)
    item = QGraphicsPixmapItem(small)
    item.setGraphicsEffect(effect)
    scene = QGraphicsScene()
    scene.addItem(item)
    image = QImage(small.size(), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    scene.render(painter, QRectF(image.rect()), QRectF(small.rect()))
    painter.end()
    return QPixmap.fromImage(image).scaled(sharp.size(), Qt.AspectRatioMode.IgnoreAspectRatio,
                                           Qt.TransformationMode.SmoothTransformation)
