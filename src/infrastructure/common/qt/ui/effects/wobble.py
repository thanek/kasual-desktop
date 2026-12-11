"""A button's picture swinging out of shape and back like a plucked spring, for as long as the swing lasts."""

import math
from collections.abc import Callable

from PyQt6.QtCore import QPointF, QRectF, Qt, QVariantAnimation
from PyQt6.QtGui import QPainter, QPixmap
from PyQt6.QtWidgets import QGraphicsEffect, QWidget

_DURATION_MS = 620
_SWINGS = 2.1
_DAMPING = 2.8

Deform = Callable[[QPainter, QPixmap, float], None]


def swing_at(progress: float) -> float:
    return _raw_swing(progress) / _raw_swing(_PEAK)


def _raw_swing(progress: float) -> float:
    fading = math.exp(-_DAMPING * progress) * (1 - progress)
    return math.sin(2 * math.pi * _SWINGS * progress) * fading


_PEAK = max((step / 1000 for step in range(1000)), key=_raw_swing)


def wobble(button: QWidget, deform: Deform, reach: float) -> None:
    worn_already = button.graphicsEffect()
    if worn_already is None or isinstance(worn_already, Wobble):
        button.setGraphicsEffect(Wobble(button, deform, reach))


class Wobble(QGraphicsEffect):
    def __init__(self, button: QWidget, deform: Deform, reach: float) -> None:
        super().__init__(button)
        self._deform = deform
        self._margin = math.ceil(reach) + 1
        self._reach = reach
        self._swing = 0.0
        self._animation = QVariantAnimation(self)
        self._animation.setStartValue(0.0)
        self._animation.setEndValue(1.0)
        self._animation.setDuration(_DURATION_MS)
        self._animation.valueChanged.connect(self._sway)
        self._animation.finished.connect(self._settle)
        self._animation.start()

    def boundingRectFor(self, source: QRectF) -> QRectF:
        return source.adjusted(-self._margin, -self._margin, self._margin, self._margin)

    def draw(self, painter: QPainter) -> None:
        picture, offset = self.sourcePixmap(Qt.CoordinateSystem.LogicalCoordinates,
                                            QGraphicsEffect.PixmapPadMode.NoPad)
        if not picture.isNull():
            painter.drawPixmap(QPointF(offset.x() - self._margin, offset.y() - self._margin),
                               self._deformed(picture))

    def _sway(self, progress: float) -> None:
        self._swing = swing_at(progress)
        self.update()

    def _settle(self) -> None:
        self.setEnabled(False)

    def _deformed(self, picture: QPixmap) -> QPixmap:
        ratio = picture.devicePixelRatio()
        margin = round(self._margin * ratio)
        canvas = QPixmap(picture.width() + 2 * margin, picture.height() + 2 * margin)
        canvas.fill(Qt.GlobalColor.transparent)
        painter = QPainter(canvas)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.translate(margin, margin)
        self._deform(painter, picture, self._swing * self._reach * ratio)
        painter.end()
        canvas.setDevicePixelRatio(ratio)
        return canvas
