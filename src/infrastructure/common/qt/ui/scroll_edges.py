"""Scrolled content that blurs and fades out where it slides under the edge of its card."""

from PyQt6.QtCore import QPointF, QRect, Qt
from PyQt6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPixmap
from PyQt6.QtWidgets import QGraphicsEffect, QScrollArea, QScrollBar

from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.blur import blurred
from infrastructure.common.qt.ui.theme import ScrollEdge

_RAMP_STEPS = 8
_OPAQUE = 255


def soften_edges(scroll: QScrollArea) -> None:
    edge = styles.scroll_edge()
    if edge is None:
        return
    effect = SoftEdges(edge, scroll.verticalScrollBar())
    scroll.viewport().setGraphicsEffect(effect)


class SoftEdges(QGraphicsEffect):
    def __init__(self, edge: ScrollEdge, bar: QScrollBar) -> None:
        super().__init__()
        self._edge = edge
        self._bar = bar
        bar.valueChanged.connect(self.update)
        bar.rangeChanged.connect(self.update)

    def draw(self, painter: QPainter) -> None:
        sharp, offset = self.sourcePixmap(Qt.CoordinateSystem.LogicalCoordinates)
        above, below = self._hidden_above(), self._hidden_below()
        if not (above or below) or sharp.isNull():
            painter.drawPixmap(offset, sharp)
            return
        ratio = sharp.devicePixelRatio()
        image = sharp.toImage().convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        image.setDevicePixelRatio(1)
        fade = round(self._edge.fade * ratio)
        blur = self._edge.blur * ratio
        if above:
            _soften(image, QRect(0, 0, image.width(), fade), above, blur, toward=-1)
        if below:
            _soften(image, QRect(0, image.height() - fade, image.width(), fade), below, blur, toward=+1)
        image.setDevicePixelRatio(ratio)
        painter.drawImage(offset, image)

    def _hidden_above(self) -> float:
        return self._strength(self._bar.value() - self._bar.minimum())

    def _hidden_below(self) -> float:
        return self._strength(self._bar.maximum() - self._bar.value())

    def _strength(self, hidden_px: int) -> float:
        return min(max(hidden_px, 0) / self._edge.fade, 1.0)


def _soften(image: QImage, band: QRect, strength: float, blur: float, toward: int) -> None:
    band = band.intersected(image.rect())
    if band.isEmpty():
        return
    reach = round(2 * blur)
    inward = band.adjusted(0, 0, 0, reach) if toward < 0 else band.adjusted(0, -reach, 0, 0)
    source = inward.intersected(image.rect())
    smudged = blurred(QPixmap.fromImage(image.copy(source)), blur).toImage()
    smudged = smudged.copy(band.translated(-source.topLeft()))
    smudged = smudged.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    kept = image.copy(band)
    _mask(kept, strength, toward, smudge=False)
    _mask(smudged, strength, toward, smudge=True)

    painter = QPainter(image)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
    painter.drawImage(band.topLeft(), kept)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
    painter.drawImage(band.topLeft(), smudged)
    painter.end()


def _mask(layer: QImage, strength: float, toward: int, smudge: bool) -> None:
    painter = QPainter(layer)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    painter.fillRect(layer.rect(), _ramp(layer.height(), strength, toward, smudge))
    painter.end()


def _ramp(height: int, strength: float, toward: int, smudge: bool) -> QLinearGradient:
    inner, outer = (QPointF(0, height), QPointF(0, 0)) if toward < 0 else (QPointF(0, 0), QPointF(0, height))
    ramp = QLinearGradient(inner, outer)
    for step in range(_RAMP_STEPS + 1):
        depth = step / _RAMP_STEPS
        under_edge = strength * _smoothstep(depth)
        smudge_share = under_edge if smudge else 1.0 - under_edge
        visible = 1.0 - under_edge
        ramp.setColorAt(depth, QColor(0, 0, 0, round(_OPAQUE * smudge_share * visible)))
    return ramp


def _smoothstep(x: float) -> float:
    return x * x * (3 - 2 * x)
