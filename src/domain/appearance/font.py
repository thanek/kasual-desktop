"""The typeface Kasual Desktop writes with, and the one it will write with after a restart."""

from domain.appearance.worn_after_restart import LookPreference, WornAfterRestart
from domain.shared.i18n import translate

SYSTEM_FONT = "system"
INTER = "inter"
OUTFIT = "outfit"
PLUS_JAKARTA_SANS = "plus_jakarta_sans"
FONTS = (SYSTEM_FONT, INTER, OUTFIT, PLUS_JAKARTA_SANS)
DEFAULT_FONT = PLUS_JAKARTA_SANS

FontPreference = LookPreference


def font_label(font: str) -> str:
    return {
        SYSTEM_FONT: translate("Kasual Desktop", "System"),
        INTER: "Inter",
        OUTFIT: "Outfit",
        PLUS_JAKARTA_SANS: "Plus Jakarta Sans",
    }[font]


class FontSelection(WornAfterRestart):
    def __init__(self, preference: FontPreference) -> None:
        super().__init__(preference, FONTS, font_label)
