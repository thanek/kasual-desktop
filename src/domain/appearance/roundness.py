"""How round the corners of Kasual Desktop's chrome are, from square to the theme's own, worn after a restart the user agrees to."""

from enum import IntEnum
from typing import Protocol

from domain.appearance.theme import AskToConfirm, Restart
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

    def adjusted(self, step: int) -> "Roundness":
        return Roundness(max(Roundness.OFF, min(Roundness.MAXIMAL, self + step)))


class RoundnessPreference(Protocol):
    def chosen(self) -> Roundness: ...
    def set_chosen(self, roundness: Roundness) -> None: ...


class RoundnessSelection:
    def __init__(self, preference: RoundnessPreference, restart: Restart, ask: AskToConfirm) -> None:
        self._preference = preference
        self._restart = restart
        self._ask = ask
        self._worn = preference.chosen()
        self._unsettled = False

    @property
    def worn(self) -> Roundness:
        return self._worn

    def chosen(self) -> Roundness:
        return self._preference.chosen()

    def choose(self, roundness: Roundness) -> bool:
        if roundness == self.chosen():
            return False
        self._preference.set_chosen(roundness)
        self._unsettled = True
        return True

    def offer_restart(self) -> None:
        if not self._unsettled:
            return
        self._unsettled = False
        if self.chosen() != self._worn:
            self._ask(translate(
                "Kasual Desktop",
                "The new corners will be worn after a restart. Restart Kasual Desktop now?"),
                self._restart.restart)
