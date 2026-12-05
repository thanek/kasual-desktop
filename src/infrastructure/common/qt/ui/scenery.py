"""What lies behind Kasual Desktop's tiles: the wallpaper fitted to the window, sharp or blurred."""

from PyQt6.QtCore import QPoint, QSize, Qt
from PyQt6.QtGui import QColor, QPainter, QPixmap

from infrastructure.common.qt.ui.blur import blurred


class Scenery:
    def __init__(self, picture: QPixmap | None, fill: str) -> None:
        self._picture = _usable(picture)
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

    def wear(self, picture: QPixmap | None) -> None:
        self._picture = _usable(picture)
        self._sharp = self._fitted(self._size)
        self._blurred.clear()

    def paint(self, painter: QPainter) -> None:
        painter.drawPixmap(QPoint(0, 0), self._sharp)

    def blurred(self, radius: float) -> QPixmap:
        if radius not in self._blurred:
            self._blurred[radius] = blurred(self._sharp, radius)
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


def _usable(picture: QPixmap | None) -> QPixmap | None:
    return picture if picture is not None and not picture.isNull() else None
