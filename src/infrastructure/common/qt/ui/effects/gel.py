"""An interface made of gel: buttons are pulled after the focus and squashed by a press, panels spring in and out."""

import math
from collections.abc import Callable
from functools import partial

from PyQt6.QtCore import QEasingCurve, QPointF, QRectF
from PyQt6.QtGui import QPainter, QPixmap
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.effects.effect import Direction, InterfaceEffect, Unfolding
from infrastructure.common.qt.ui.effects.sway import Pose, bring_in, send_off
from infrastructure.common.qt.ui.effects.wobble import wobble

_PULL_SHARE = 0.16
_LONGEST_PULL_PX = 20
_SQUASH_SHARE = 0.08
_DEEPEST_SQUASH_PX = 10
_WIDENING_PER_DEPTH = 0.5
_STRIPS_FOR_A_SMOOTH_EDGE = 120
_PANEL_ENTERS_MS = 560
_PANEL_LEAVES_MS = 170
_PANEL_ENTERS_FROM = 0.84
_PANEL_LEAVES_AT = 0.86
_PANEL_DAMPING = 5.0
_PANEL_SWINGS = 1.6
_HEIGHT_LAG = math.pi / 3
_FADE_IN_SPEED = 6
_UNFOLD_MS = 520
_FOLD_MS = 220
_UNFOLD_DAMPING = 7.0
_UNFOLD_SWINGS = 1.7

_ease_in_back = QEasingCurve(QEasingCurve.Type.InBack).valueForProgress


def _springing_open(progress: float) -> float:
    fading = math.exp(-_UNFOLD_DAMPING * progress) * (1 - progress)
    return 1 - fading * math.cos(2 * math.pi * _UNFOLD_SWINGS * progress)


class Gel(InterfaceEffect):
    lively = True
    unfolding = Unfolding(_UNFOLD_MS, _FOLD_MS, _springing_open, _ease_in_back, full_motion=True)

    def focus_lost(self, button: QWidget, towards: Direction) -> None:
        reach = min(_shorter_side(button) * _PULL_SHARE, _LONGEST_PULL_PX)
        bulging = min(_room(button, towards) / reach, 1.0)
        wobble(button, partial(pull, towards, bulging), reach)

    def pressed(self, button: QWidget) -> None:
        reach = min(_shorter_side(button) * _SQUASH_SHARE, _DEEPEST_SQUASH_PX)
        room = min(_room(button, Direction.LEFT), _room(button, Direction.RIGHT))
        wobble(button, partial(squash, min(room / reach, _WIDENING_PER_DEPTH)), reach)

    def panel_enters(self, panel: QWidget, origin: QPointF) -> None:
        bring_in(panel, origin, springing_in, _PANEL_ENTERS_MS)

    def panel_leaves(self, panel: QWidget, origin: QPointF, gone: Callable[[], None]) -> None:
        send_off(panel, origin, _swelling_then_shrinking, _PANEL_LEAVES_MS, gone)


def springing_in(progress: float) -> Pose:
    """Width and height spring back out of step, as gel does."""
    short_by = (1 - _PANEL_ENTERS_FROM) * math.exp(-_PANEL_DAMPING * progress) * (1 - progress)
    phase = 2 * math.pi * _PANEL_SWINGS * progress
    return Pose(1 - short_by * math.cos(phase), 1 - short_by * math.cos(phase - _HEIGHT_LAG),
                min(1.0, progress * _FADE_IN_SPEED))


def _swelling_then_shrinking(progress: float) -> float:
    return 1 - (1 - _PANEL_LEAVES_AT) * _ease_in_back(progress)


def pull(towards: Direction, bulging: float, painter: QPainter, picture: QPixmap, reach: float) -> None:
    """The near edge bulges as far as there is room for it; the far edge caves in by the rest."""
    width, height = picture.width(), picture.height()
    across = height if towards.is_horizontal else width
    strip_px = math.ceil(across / _STRIPS_FOR_A_SMOOTH_EDGE)
    for start in range(0, across, strip_px):
        thickness = min(strip_px, across - start)
        bow = reach * _bow((start + thickness / 2) / across)
        if towards.is_horizontal:
            strip = QRectF(0, start, width, thickness)
        else:
            strip = QRectF(start, 0, thickness, height)
        painter.drawPixmap(_pulled(strip, towards, bow * bulging, bow * (1 - bulging)), picture, strip)


def squash(widening: float, painter: QPainter, picture: QPixmap, depth: float) -> None:
    whole = QRectF(0, 0, picture.width(), picture.height())
    aside = depth * widening
    painter.drawPixmap(whole.adjusted(-aside, depth, aside, 0), picture, whole)


def _pulled(strip: QRectF, towards: Direction, near: float, far: float) -> QRectF:
    return {
        Direction.LEFT: strip.adjusted(-near, 0, -far, 0),
        Direction.RIGHT: strip.adjusted(far, 0, near, 0),
        Direction.UP: strip.adjusted(0, -near, 0, -far),
        Direction.DOWN: strip.adjusted(0, far, 0, near),
    }[towards]


def _bow(along: float) -> float:
    return math.sin(math.pi * along) ** 2


def _shorter_side(button: QWidget) -> int:
    return min(button.width(), button.height())


def _room(button: QWidget, towards: Direction) -> int:
    parent = button.parentWidget()
    place = button.geometry()
    return max(0, {
        Direction.LEFT: place.left(),
        Direction.RIGHT: parent.width() - place.right() - 1,
        Direction.UP: place.top(),
        Direction.DOWN: parent.height() - place.bottom() - 1,
    }[towards])
