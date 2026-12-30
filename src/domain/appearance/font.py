"""The typeface Kasual Desktop writes with, worn the moment it is chosen."""

from collections.abc import Callable

from domain.appearance.look_choices import LookPreference
from domain.appearance.worn_at_once import WornAtOnce
from domain.shared.i18n import translate

SYSTEM_FONT = "system"
INTER = "inter"
OUTFIT = "outfit"
PLUS_JAKARTA_SANS = "plus_jakarta_sans"
FONTS = (SYSTEM_FONT, INTER, OUTFIT, PLUS_JAKARTA_SANS)
DEFAULT_FONT = PLUS_JAKARTA_SANS

FontPreference = LookPreference[str]


def font_label(font: str) -> str:
    return {
        SYSTEM_FONT: translate("Kasual Desktop", "System"),
        INTER: "Inter",
        OUTFIT: "Outfit",
        PLUS_JAKARTA_SANS: "Plus Jakarta Sans",
    }[font]


class FontSelection(WornAtOnce[str]):
    def __init__(self, preference: FontPreference, wear: Callable[[str], None]) -> None:
        super().__init__(preference, FONTS, font_label, wear)
