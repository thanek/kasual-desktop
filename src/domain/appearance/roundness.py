"""How round the corners of Kasual Desktop's chrome are, from square to the theme's own, worn from the next start."""

from enum import IntEnum

from domain.appearance.look_choices import LookPreference
from domain.appearance.worn_after_restart import WornAfterRestart
from domain.shared.i18n import translate


class Roundness(IntEnum):
    OFF = 0
    MINIMAL = 1
    MEDIUM = 2
    MAXIMAL = 3

    @property
    def scale(self) -> float:
        return self / Roundness.MAXIMAL

    @property
    def label(self) -> str:
        return {
            Roundness.OFF: translate("Roundness", "Off"),
            Roundness.MINIMAL: translate("Roundness", "Minimal"),
            Roundness.MEDIUM: translate("Roundness", "Medium"),
            Roundness.MAXIMAL: translate("Roundness", "Maximal"),
        }[self]


RoundnessPreference = LookPreference[Roundness]


class RoundnessSelection(WornAfterRestart[Roundness]):
    def __init__(self, preference: RoundnessPreference) -> None:
        super().__init__(preference, tuple(Roundness), lambda roundness: roundness.label)

    def choose(self, roundness: Roundness) -> bool:
        if roundness == self.chosen():
            return False
        super().choose(roundness)
        return True
