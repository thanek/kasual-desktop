"""Floods what every shown Kasual Desktop surface paints with one colour, keeping its transparency, so a screenshot gives away whatever else is on screen."""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QImage, QPainter, QPaintEvent, QScreen
from PyQt6.QtWidgets import QApplication, QWidget

PROBE_COLOR = QColor(255, 0, 255)


def _silhouette(surface: QWidget) -> QImage:
    image = surface.grab().toImage().convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    painter = QPainter(image)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    painter.fillRect(image.rect(), PROBE_COLOR)
    painter.end()
    return image


class _Flood(QWidget):
    def __init__(self, surface: QWidget, silhouette: QImage) -> None:
        super().__init__(surface)
        self._silhouette = silhouette
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setGeometry(surface.rect())
        self.show()
        self.raise_()

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.drawImage(self.rect(), self._silhouette)


def _shown_surfaces() -> list[QWidget]:
    return [widget for widget in QApplication.topLevelWidgets() if widget.isVisible()]


def _native_geometry(screen: QScreen) -> list[int]:
    geometry, ratio = screen.geometry(), screen.devicePixelRatio()
    return [round(geometry.x() * ratio), round(geometry.y() * ratio),
            round(geometry.width() * ratio), round(geometry.height() * ratio)]


class SurfaceProbe:
    def __init__(self) -> None:
        self._floods: list[_Flood] = []

    def flood(self) -> dict:
        self.recede()
        surfaces = _shown_surfaces()
        silhouettes = [_silhouette(surface) for surface in surfaces]
        self._floods = [_Flood(surface, silhouette)
                        for surface, silhouette in zip(surfaces, silhouettes)]
        largest = max(surfaces, key=lambda s: s.width() * s.height(), default=None)
        screen = largest.screen() if largest is not None else QApplication.primaryScreen()
        return {
            'color': PROBE_COLOR.name(),
            'screen': _native_geometry(screen),
            'surfaces': [[s.objectName() or type(s).__name__, s.x(), s.y(), s.width(), s.height()]
                         for s in surfaces],
        }

    def recede(self) -> None:
        for flood in self._floods:
            flood.hide()
            flood.deleteLater()
        self._floods = []
