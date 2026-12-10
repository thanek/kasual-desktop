"""Soft orbs in the colours of a tile's icon, drifting slowly across the tile."""

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QRadialGradient

from domain.appearance.palette import Rgb, palette_of

ORB_COUNT = 6
SMALLEST_RADIUS_SHARE = 0.45
LARGEST_RADIUS_SHARE = 0.75
SHORTEST_PERIOD_S = 14.0
LONGEST_PERIOD_S = 32.0
SHORTEST_REACH_SHARE = 0.15
LONGEST_REACH_SHARE = 0.35
_HOME_MARGIN_SHARE = 0.2
_CORE_ALPHA = 220
_HALO_ALPHA = 110
_HALO_STOP = 0.45
_FULL_TURN = 2 * math.pi


@dataclass(frozen=True)
class Orb:
    color: QColor
    radius_share: float
    home: QPointF
    reach: QPointF
    period_s: QPointF
    phase: QPointF

    def center_in(self, frame: QRectF, seconds: float) -> QPointF:
        wander_x = self.reach.x() * math.sin(_FULL_TURN * seconds / self.period_s.x() + self.phase.x())
        wander_y = self.reach.y() * math.cos(_FULL_TURN * seconds / self.period_s.y() + self.phase.y())
        return QPointF(frame.left() + frame.width() * (self.home.x() + wander_x),
                       frame.top() + frame.height() * (self.home.y() + wander_y))


def orbs_from(pixels: Sequence[Rgb], seed: int) -> tuple[Orb, ...]:
    lights = palette_of(pixels).lights
    chance = random.Random(seed)
    return tuple(_orb(QColor(*lights[i % len(lights)]), chance) for i in range(ORB_COUNT))


def paint_orbs(painter: QPainter, frame: QRectF, orbs: Sequence[Orb], seconds: float, *, on_light: bool) -> None:
    painter.save()
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setCompositionMode(orbs_blend(on_light))
    for orb in orbs:
        _paint_orb(painter, orb.center_in(frame, seconds), orb.radius_share * frame.width(), orb.color)
    painter.restore()


def orbs_blend(on_light: bool) -> QPainter.CompositionMode:
    return (QPainter.CompositionMode.CompositionMode_Multiply if on_light
            else QPainter.CompositionMode.CompositionMode_Screen)


def _orb(color: QColor, chance: random.Random) -> Orb:
    def share(low: float, high: float) -> float:
        return chance.uniform(low, high)

    def pair(low: float, high: float) -> QPointF:
        return QPointF(share(low, high), share(low, high))

    return Orb(color=color,
               radius_share=share(SMALLEST_RADIUS_SHARE, LARGEST_RADIUS_SHARE),
               home=pair(_HOME_MARGIN_SHARE, 1 - _HOME_MARGIN_SHARE),
               reach=pair(SHORTEST_REACH_SHARE, LONGEST_REACH_SHARE),
               period_s=pair(SHORTEST_PERIOD_S, LONGEST_PERIOD_S),
               phase=pair(0, _FULL_TURN))


def _paint_orb(painter: QPainter, center: QPointF, radius: float, color: QColor) -> None:
    glow = QRadialGradient(center, radius)
    glow.setColorAt(0, _faded(color, _CORE_ALPHA))
    glow.setColorAt(_HALO_STOP, _faded(color, _HALO_ALPHA))
    glow.setColorAt(1, _faded(color, 0))
    painter.setBrush(glow)
    painter.drawEllipse(center, radius, radius)


def _faded(color: QColor, alpha: int) -> QColor:
    faded = QColor(color)
    faded.setAlpha(alpha)
    return faded
