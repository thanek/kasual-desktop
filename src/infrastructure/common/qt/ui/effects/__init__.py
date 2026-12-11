"""The effect the interface wears: which one is on, and what sets it off."""

from domain.appearance.interface_effect import GEL, NO_EFFECT, SMOOTH
from infrastructure.common.qt.ui.effects.effect import InterfaceEffect
from infrastructure.common.qt.ui.effects.gel import Gel
from infrastructure.common.qt.ui.effects.smooth import Smooth

_EFFECTS: dict[str, InterfaceEffect] = {NO_EFFECT: InterfaceEffect(), SMOOTH: Smooth(), GEL: Gel()}

_worn = _EFFECTS[NO_EFFECT]


def wear(effect: str) -> None:
    global _worn
    _worn = _EFFECTS[effect]


def worn() -> InterfaceEffect:
    return _worn
