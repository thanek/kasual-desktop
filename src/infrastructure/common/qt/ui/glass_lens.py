"""A glass lens painted in Qt: the scenery behind a rounded rect, bent outwards along its bevel."""

import math
from dataclasses import dataclass

from PyQt6.QtCore import QPointF, QRectF, QSize
from PyQt6.QtGui import QBrush, QPainter, QPainterPath, QPixmap, QTransform

_GLASS_INDEX = 1.5
_EDGE_DEVIATION = 0.84107
_FLAT_SLOPE_GUARD = 1e-4
_RING_DEPTHS_PX = (0, 1, 2, 3, 4, 6, 8, 10, 13, 16, 20, 25, 31, 38)


@dataclass(frozen=True)
class Lens:
    refraction: float
    bevel: float
    blur: float


def bend(lens: Lens, depth: float) -> float:
    rim = min(max(1.0 - depth / max(lens.bevel, 1.0), 0.0), 1.0)
    slope = rim ** 3 * max(1.0 - rim ** 4, _FLAT_SLOPE_GUARD) ** -0.75
    tilt = math.atan(slope)
    deviation = tilt - math.asin(math.sin(tilt) / _GLASS_INDEX)
    return lens.refraction * deviation / _EDGE_DEVIATION


def paint_lens(painter: QPainter, area: QRectF, radius: float, lens: Lens,
               scenery: QPixmap, seen_from: QPointF) -> None:
    view = _view_as_coarse_as_the_blur(area.size().toSize(), radius, lens, scenery, seen_from)
    _paint_view(painter, area, radius, view)


def _paint_view(painter: QPainter, area: QRectF, radius: float, view: QPixmap) -> None:
    glass = QBrush(view)
    glass.setTransform(QTransform.fromTranslate(area.x(), area.y()))
    shape = QPainterPath()
    shape.addRoundedRect(area, radius, radius)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.fillPath(shape, glass)
    painter.restore()


def _view_as_coarse_as_the_blur(size: QSize, radius: float, lens: Lens,
                                scenery: QPixmap, seen_from: QPointF) -> QPixmap:
    view = QPixmap(size)
    area = QRectF(view.rect())
    painter = QPainter(view)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    painter.drawPixmap(area, scenery, area.translated(seen_from))
    for depth in _RING_DEPTHS_PX:
        ring = area.adjusted(depth, depth, -depth, -depth)
        if ring.width() <= 0 or ring.height() <= 0:
            break
        corner = max(radius - depth, 0.0)
        shape = QPainterPath()
        shape.addRoundedRect(ring, corner, corner)
        painter.setClipPath(shape)
        reach = bend(lens, depth)
        behind = ring.translated(seen_from).adjusted(-reach, -reach, reach, reach)
        painter.drawPixmap(ring, scenery, behind)
    painter.end()
    return view
