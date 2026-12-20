"""How an animated wallpaper moves: a few settings, each a share of the animation as it was made, from a quarter to double."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from domain.shared.i18n import translate

AS_MADE = 100
LOWEST = 25
HIGHEST = 200
STEP = 25


class Setting(StrEnum):
    SPEED = "speed"
    SIZE = "size"
    GLOW = "glow"
    WAVES = "waves"
    SPARKLES = "sparkles"
    SWIRL = "swirl"
    CONTRAST = "contrast"


@dataclass(frozen=True)
class Tuning:
    levels: Mapping[Setting, int] = field(default_factory=dict)

    def level(self, setting: Setting) -> int:
        return self.levels.get(setting, AS_MADE)

    def share(self, setting: Setting) -> float:
        return self.level(setting) / AS_MADE

    def stepped(self, setting: Setting, steps: int) -> "Tuning":
        return self.with_level(setting, self.level(setting) + steps * STEP)

    def with_level(self, setting: Setting, level: int) -> "Tuning":
        snapped = max(LOWEST, min(HIGHEST, round(level / STEP) * STEP))
        levels = {kept: value for kept, value in self.levels.items() if kept is not setting}
        if snapped != AS_MADE:
            levels[setting] = snapped
        return Tuning(levels)


def setting_label(setting: Setting) -> str:
    labels = {Setting.SPEED: translate("Kasual Desktop", "Speed"),
              Setting.SIZE: translate("Kasual Desktop", "Size"),
              Setting.GLOW: translate("Kasual Desktop", "Glow"),
              Setting.WAVES: translate("Kasual Desktop", "Wave height"),
              Setting.SPARKLES: translate("Kasual Desktop", "Sparkles"),
              Setting.SWIRL: translate("Kasual Desktop", "Swirl"),
              Setting.CONTRAST: translate("Kasual Desktop", "Contrast")}
    return labels[setting]


def level_label(level: int) -> str:
    return f"{level}%"
