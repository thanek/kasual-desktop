from collections.abc import Iterable, Mapping
from enum import StrEnum

from kasual_kit.pad_controls import PadButton
from kasual_kit.pad_frame import PadAnalog


class RecallButton(StrEnum):
    HOME   = "HOME"
    SELECT = "SELECT"
    START  = "START"
    LB     = "LB"
    RB     = "RB"
    L3     = "L3"
    R3     = "R3"
    A      = "A"
    B      = "B"
    X      = "X"
    Y      = "Y"
    UP     = "UP"
    DOWN   = "DOWN"
    LEFT   = "LEFT"
    RIGHT  = "RIGHT"


DIRECTIONS = frozenset({RecallButton.UP, RecallButton.DOWN, RecallButton.LEFT, RecallButton.RIGHT})

RECALL_BUTTON_OF: dict[PadButton, RecallButton] = {
    PadButton.SOUTH:  RecallButton.A,
    PadButton.EAST:   RecallButton.B,
    PadButton.WEST:   RecallButton.X,
    PadButton.NORTH:  RecallButton.Y,
    PadButton.TL:     RecallButton.LB,
    PadButton.TR:     RecallButton.RB,
    PadButton.START:  RecallButton.START,
    PadButton.SELECT: RecallButton.SELECT,
    PadButton.THUMBL: RecallButton.L3,
    PadButton.THUMBR: RecallButton.R3,
}

_DPAD_DIRECTIONS: dict[PadAnalog, tuple[RecallButton, RecallButton]] = {
    PadAnalog.DPAD_X: (RecallButton.LEFT, RecallButton.RIGHT),
    PadAnalog.DPAD_Y: (RecallButton.UP, RecallButton.DOWN),
}

_PRESSED_FROM = 0.5


def in_order(buttons: Iterable[RecallButton]) -> list[RecallButton]:
    return sorted(buttons, key=list(RecallButton).index)


class DpadDirections:
    def __init__(self) -> None:
        self._held: dict[PadAnalog, RecallButton] = {}

    def changes(self, analogs: Mapping[PadAnalog, float]) -> list[tuple[RecallButton, bool]]:
        changes: list[tuple[RecallButton, bool]] = []
        for analog in _DPAD_DIRECTIONS.keys() & analogs.keys():
            now, before = _direction(analog, analogs[analog]), self._held.pop(analog, None)
            if now is not None:
                self._held[analog] = now
            if now is before:
                continue
            if before is not None:
                changes.append((before, False))
            if now is not None:
                changes.append((now, True))
        return changes

    def forget(self) -> None:
        self._held.clear()


def _direction(analog: PadAnalog, deflection: float) -> RecallButton | None:
    if abs(deflection) < _PRESSED_FROM:
        return None
    negative, positive = _DPAD_DIRECTIONS[analog]
    return negative if deflection < 0 else positive
