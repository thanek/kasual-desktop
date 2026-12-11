"""How the interface moves: buttons when they lose the focus or are pressed, panels when they come and go. Worn at once."""

from collections.abc import Callable

from domain.appearance.worn_after_restart import LookPreference
from domain.shared.choice import Choice
from domain.shared.i18n import translate

NO_EFFECT = "none"
SMOOTH = "smooth"
GEL = "gel"
INTERFACE_EFFECTS = (NO_EFFECT, SMOOTH, GEL)
DEFAULT_EFFECT = SMOOTH

InterfaceEffectPreference = LookPreference


def interface_effect_label(effect: str) -> str:
    return {
        NO_EFFECT: translate("Kasual Desktop", "No effect"),
        SMOOTH: translate("Kasual Desktop", "Smooth"),
        GEL: translate("Kasual Desktop", "Gel"),
    }[effect]


class InterfaceEffectSelection:
    def __init__(self, preference: InterfaceEffectPreference, wear: Callable[[str], None]) -> None:
        self._preference = preference
        self._wear = wear
        wear(preference.chosen())

    def choices(self) -> list[Choice[str]]:
        chosen = self._preference.chosen()
        return [Choice(interface_effect_label(effect), effect, pickable=True, chosen=effect == chosen)
                for effect in INTERFACE_EFFECTS]

    def choose(self, effect: str) -> None:
        self._preference.set_chosen(effect)
        self._wear(effect)
