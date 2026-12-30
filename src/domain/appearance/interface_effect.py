"""How the interface moves: buttons when they lose the focus or are pressed, panels when they come and go. Worn at once."""

from collections.abc import Callable

from domain.appearance.look_choices import LookPreference
from domain.appearance.worn_at_once import WornAtOnce
from domain.shared.i18n import translate

NO_EFFECT = "none"
SMOOTH = "smooth"
GEL = "gel"
INTERFACE_EFFECTS = (NO_EFFECT, SMOOTH, GEL)
DEFAULT_EFFECT = SMOOTH

InterfaceEffectPreference = LookPreference[str]


def interface_effect_label(effect: str) -> str:
    return {
        NO_EFFECT: translate("Kasual Desktop", "No effect"),
        SMOOTH: translate("Kasual Desktop", "Smooth"),
        GEL: translate("Kasual Desktop", "Gel"),
    }[effect]


class InterfaceEffectSelection(WornAtOnce[str]):
    def __init__(self, preference: InterfaceEffectPreference, wear: Callable[[str], None]) -> None:
        super().__init__(preference, INTERFACE_EFFECTS, interface_effect_label, wear)
