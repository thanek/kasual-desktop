"""Frosting painted in Qt where nothing blurs behind a pane: grain across it and a shadow just inside its edge."""

import random

from functools import cache

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QImage, QPainter, QPainterPath, QPen

_GRAIN_SIZE_PX = 160
_GRAIN_MAX_ALPHA = 14
_GRAIN_SEED = 7
_SHADOW_MAX_DEPTH_PX = 10
_SHADOW_DEPTH_PER_SHORT_SIDE = 1 / 10
_SHADOW_MAX_ALPHA = 20


def paint_matte(painter: QPainter, area: QRectF, radius: float) -> None:
    shape = QPainterPath()
    shape.addRoundedRect(area, radius, radius)
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setClipPath(shape)
    painter.fillPath(shape, QBrush(_grain()))
    _shade_inside_the_edge(painter, area, radius)
    painter.restore()


@cache
def _grain() -> QImage:
    noise = random.Random(_GRAIN_SEED)
    pixels = bytearray()
    for _ in range(_GRAIN_SIZE_PX * _GRAIN_SIZE_PX):
        alpha = noise.randint(0, _GRAIN_MAX_ALPHA)
        shade = noise.randint(0, 255) * alpha // 255
        pixels += bytes((shade, shade, shade, alpha))
    image = QImage(bytes(pixels), _GRAIN_SIZE_PX, _GRAIN_SIZE_PX,
                   QImage.Format.Format_ARGB32_Premultiplied)
    return image.copy()


def _shadow_depth(area: QRectF) -> int:
    short_side = min(area.width(), area.height())
    return max(1, min(_SHADOW_MAX_DEPTH_PX, round(short_side * _SHADOW_DEPTH_PER_SHORT_SIDE)))


def _shade_inside_the_edge(painter: QPainter, area: QRectF, radius: float) -> None:
    painter.setBrush(Qt.BrushStyle.NoBrush)
    depth = _shadow_depth(area)
    for step in range(depth):
        fading = (1 - step / depth) ** 2
        painter.setPen(QPen(QColor(0, 0, 0, int(_SHADOW_MAX_ALPHA * fading)), 1.0))
        inset = step + 0.5
        corner = max(radius - inset, 0)
        painter.drawRoundedRect(area.adjusted(inset, inset, -inset, -inset), corner, corner)
