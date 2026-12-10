"""The ground a row or grid of tiles stands on: it paints their shadows from pictures blurred only once."""

from PyQt6.QtCore import QEvent, QMargins, QRect, QRectF, QSize, Qt
from PyQt6.QtGui import QPainter, QPixmap, QRegion
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.desktop.app_tile import AppTile
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.blur import blurred
from infrastructure.common.qt.ui.styles import TileShadow

_SHADOW_BLUR_PER_BLUR_RADIUS = 3.5
_EDGE_OVERLAP_PX = 1


class TileGround(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._shadow_pictures: dict[tuple, QPixmap] = {}

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.LayoutRequest:
            self.update()
        return super().event(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        for tile in self.findChildren(AppTile, options=Qt.FindChildOption.FindDirectChildrenOnly):
            if tile.isVisible() and tile.casts_shadow and tile.shadow_area().intersects(event.rect()):
                self._paint_shadow(painter, tile)

    def _paint_shadow(self, painter: QPainter, tile: AppTile) -> None:
        area, radius = tile.shadow_area(), tile.face_radius()
        picture = self._shadow_picture(tile.full_face_size(), radius, tile.shadow())
        painter.setClipRegion(QRegion(area) - _hidden_under(tile.face_area(), radius))
        painter.drawPixmap(QRectF(area), picture, QRectF(picture.rect()))

    def _shadow_picture(self, face: QSize, radius: int, shadow: TileShadow) -> QPixmap:
        ratio = self.devicePixelRatioF()
        key = (face.width(), face.height(), radius, shadow, ratio)
        if key not in self._shadow_pictures:
            self._shadow_pictures[key] = _blurred_silhouette(face, radius, shadow, ratio)
        return self._shadow_pictures[key]


def _hidden_under(face: QRect, radius: int) -> QRegion:
    edge = max(radius, _EDGE_OVERLAP_PX)
    return (QRegion(face.adjusted(edge, _EDGE_OVERLAP_PX, -edge, -_EDGE_OVERLAP_PX))
            | QRegion(face.adjusted(_EDGE_OVERLAP_PX, edge, -_EDGE_OVERLAP_PX, -edge)))


def _blurred_silhouette(face: QSize, radius: int, shadow: TileShadow, ratio: float) -> QPixmap:
    silhouette = QPixmap(face.grownBy(_margins(shadow.blur)) * ratio)
    silhouette.fill(Qt.GlobalColor.transparent)
    painter = QPainter(silhouette)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(ratio, ratio)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(styles.qcolor(shadow.color, shadow.alpha))
    painter.drawRoundedRect(QRectF(shadow.blur, shadow.blur, face.width(), face.height()), radius, radius)
    painter.end()
    return blurred(silhouette, shadow.blur * ratio / _SHADOW_BLUR_PER_BLUR_RADIUS)


def _margins(width: int) -> QMargins:
    return QMargins(width, width, width, width)
