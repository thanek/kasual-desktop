"""An interface that only grows and shrinks, gently: tiles under the focus, panels as they come and go."""

from collections.abc import Callable

from PyQt6.QtCore import QEasingCurve, QPointF
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.effects.effect import Growth, InterfaceEffect, Unfolding, ease_out
from infrastructure.common.qt.ui.effects.sway import Pose, bring_in, send_off

_TILE_GROWS_MS = 300
_UNFOLD_MS = 320
_FOLD_MS = 240
_PANEL_ENTERS_MS = 280
_PANEL_LEAVES_MS = 180
_PANEL_SMALLEST = 0.9
_FADE_IN_SPEED = 2


class Smooth(InterfaceEffect):
    lively = True
    unfolding = Unfolding(_UNFOLD_MS, _FOLD_MS, ease_out, ease_out, full_motion=True)
    tile_growth = Growth(_TILE_GROWS_MS, QEasingCurve.Type.OutCubic)

    def panel_enters(self, panel: QWidget, origin: QPointF) -> None:
        bring_in(panel, origin, growing_in, _PANEL_ENTERS_MS)

    def panel_leaves(self, panel: QWidget, origin: QPointF, gone: Callable[[], None]) -> None:
        send_off(panel, origin, _shrinking, _PANEL_LEAVES_MS, gone)


def growing_in(progress: float) -> Pose:
    size = 1 - (1 - _PANEL_SMALLEST) * (1 - ease_out(progress))
    return Pose(size, size, min(1.0, progress * _FADE_IN_SPEED))


def _shrinking(progress: float) -> float:
    return 1 - (1 - _PANEL_SMALLEST) * progress ** 2
