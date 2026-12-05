"""The colours of a picture, read from a small copy of it."""

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QImage, QImageReader

from domain.appearance.palette import Rgb

_SAMPLE = QSize(64, 64)


def picture_pixels(path: str) -> list[Rgb]:
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    full = reader.size()
    if full.isValid():
        reader.setScaledSize(full.scaled(_SAMPLE, Qt.AspectRatioMode.KeepAspectRatio))
    image = reader.read()
    if image.isNull():
        return []
    image = image.convertToFormat(QImage.Format.Format_RGB32)
    return [_rgb(image, x, y) for y in range(image.height()) for x in range(image.width())]


def _rgb(image: QImage, x: int, y: int) -> Rgb:
    color = image.pixelColor(x, y)
    return color.red(), color.green(), color.blue()
