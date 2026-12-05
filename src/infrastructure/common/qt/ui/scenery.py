"""What lies behind Kasual Desktop's tiles: the wallpaper fitted to the window, sharp or blurred."""

from PyQt6.QtCore import QPoint, QRectF, QSize, Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPixmap
from PyQt6.QtWidgets import QGraphicsBlurEffect, QGraphicsPixmapItem, QGraphicsScene

_BLUR_DOWNSCALE = 4


class Scenery:
    def __init__(self, picture: QPixmap | None, fill: str) -> None:
        self._picture = picture if picture is not None and not picture.isNull() else None
        self._fill = fill
        self._size = QSize()
        self._sharp = QPixmap()
        self._blurred: dict[float, QPixmap] = {}

    def fit(self, size: QSize) -> None:
        if size == self._size:
            return
        self._size = QSize(size)
        self._sharp = self._fitted(size)
        self._blurred.clear()

    def paint(self, painter: QPainter) -> None:
        painter.drawPixmap(QPoint(0, 0), self._sharp)

    def blurred(self, radius: float) -> QPixmap:
        if radius not in self._blurred:
            self._blurred[radius] = _blur(self._sharp, radius)
        return self._blurred[radius]

    def _fitted(self, size: QSize) -> QPixmap:
        canvas = QPixmap(size)
        canvas.fill(QColor(self._fill))
        if self._picture is None or size.isEmpty():
            return canvas
        scaled = self._picture.scaled(size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                      Qt.TransformationMode.SmoothTransformation)
        painter = QPainter(canvas)
        painter.drawPixmap((size.width() - scaled.width()) // 2,
                           (size.height() - scaled.height()) // 2, scaled)
        painter.end()
        return canvas


def _blur(sharp: QPixmap, radius: float) -> QPixmap:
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
