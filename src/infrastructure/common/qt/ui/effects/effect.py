"""What an interface effect may react to; on its own it reacts to nothing and panels come and go at once."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

from PyQt6.QtCore import QEasingCurve, QPointF
from PyQt6.QtWidgets import QWidget

CENTRE = QPointF(0.5, 0.5)
TOP_EDGE = QPointF(0.5, 0.0)
BOTTOM_EDGE = QPointF(0.5, 1.0)


class Direction(Enum):
    LEFT = (-1, 0)
    RIGHT = (1, 0)
    UP = (0, -1)
    DOWN = (0, 1)

    @property
    def is_horizontal(self) -> bool:
        return self in (Direction.LEFT, Direction.RIGHT)


@dataclass(frozen=True)
class Unfolding:
    """How a panel pulled down from an edge grows and shrinks: the share of its height over time.

    In full motion it runs to the very height of its content, and over apps too."""
    open_ms: int
    close_ms: int
    opening: Callable[[float], float]
    closing: Callable[[float], float]
    full_motion: bool = False


@dataclass(frozen=True)
class Growth:
    duration_ms: int
    curve: QEasingCurve.Type


ease_out = QEasingCurve(QEasingCurve.Type.OutCubic).valueForProgress

PLAIN_MS = 180


class InterfaceEffect:
    lively = False
    unfolding = Unfolding(PLAIN_MS, PLAIN_MS, ease_out, ease_out)
    tile_growth = Growth(160, QEasingCurve.Type.OutCubic)

    def focus_lost(self, button: QWidget, towards: Direction) -> None:
        pass

    def focus_gained(self, button: QWidget, towards: Direction) -> None:
        pass

    def pressed(self, button: QWidget) -> None:
        pass

    def panel_enters(self, panel: QWidget, origin: QPointF) -> None:
        pass

    def panel_leaves(self, panel: QWidget, origin: QPointF, gone: Callable[[], None]) -> None:
        gone()
