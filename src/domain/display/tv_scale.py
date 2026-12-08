"""How much larger Kasual Desktop draws on each screen, so it reads like on a Full HD television."""

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

_FULL_HD_WIDTH = 1920
_FULL_HD_HEIGHT = 1080
_STEPS_PER_UNIT = 4
UNSCALED = 1.0


@dataclass(frozen=True)
class ScreenSize:
    name: str
    width: int
    height: int


def scale_for(width: int, height: int) -> float:
    full_hd_multiple = min(width / _FULL_HD_WIDTH, height / _FULL_HD_HEIGHT)
    whole_steps = math.floor(full_hd_multiple * _STEPS_PER_UNIT) / _STEPS_PER_UNIT
    return max(UNSCALED, whole_steps)


def scales_for(screens: Iterable[ScreenSize], remembered: Mapping[str, float]) -> dict[str, float]:
    scales = dict(remembered)
    for screen in screens:
        scales[screen.name] = scale_for(screen.width, screen.height)
    return {name: scale for name, scale in scales.items() if scale != UNSCALED}
