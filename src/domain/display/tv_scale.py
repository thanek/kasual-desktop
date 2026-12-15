"""How much larger Kasual Desktop draws on each screen, so a tile fills the same share of its height
whatever the resolution."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from fractions import Fraction

_FULL_HD_WIDTH = 1920
_FULL_HD_HEIGHT = 1080
_UNSCALED_TILE_SHARE_OF_FULL_HD = Fraction(1, 3)
_DECIMALS = 2
UNSCALED = 1.0


@dataclass(frozen=True)
class ScreenSize:
    name: str
    width: int
    height: int


def scale_for(width: int, height: int, tile_share: Fraction) -> float:
    screen_to_full_hd = min(Fraction(width, _FULL_HD_WIDTH), Fraction(height, _FULL_HD_HEIGHT))
    return float(round(screen_to_full_hd * tile_share / _UNSCALED_TILE_SHARE_OF_FULL_HD, _DECIMALS))


def scales_for(screens: Iterable[ScreenSize], remembered: Mapping[str, float],
               tile_share: Fraction) -> dict[str, float]:
    scales = dict(remembered)
    for screen in screens:
        scales[screen.name] = scale_for(screen.width, screen.height, tile_share)
    if shared_shrink(scales) < UNSCALED:
        return scales
    return {name: scale for name, scale in scales.items() if scale != UNSCALED}


def scales_for_foreign_apps(screens: Iterable[ScreenSize]) -> dict[str, float]:
    scales = scales_for(screens, {}, _UNSCALED_TILE_SHARE_OF_FULL_HD)
    return {name: scale for name, scale in scales.items() if scale > UNSCALED}


def shared_shrink(scales: Mapping[str, float]) -> float:
    return min([UNSCALED, *scales.values()])


def scale_on(screen_name: str, scales: Mapping[str, float]) -> float:
    return scales.get(screen_name, shared_shrink(scales))
