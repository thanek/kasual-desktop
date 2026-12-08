"""The typeface Kasual Desktop writes with, and the one it will write with after a restart."""

from domain.appearance.worn_after_restart import LookPreference, WornAfterRestart
from domain.shared.i18n import translate

SYSTEM_FONT = "system"
ADWAITA_SANS = "adwaita_sans"
ADWAITA_SANS = "adwaita_sans"
SATOSHI = "satoshi"
UBUNTU_MONO = "ubuntu_mono"
FONTS = (SYSTEM_FONT, ADWAITA_SANS, SATOSHI, UBUNTU_MONO)

FontPreference = LookPreference


def font_label(font: str) -> str:
    return {
        SYSTEM_FONT: translate("Kasual Desktop", "System"),
        ADWAITA_SANS: "Adwaita Sans",
        ADWAITA_SANS: "Adwaita Sans",
        SATOSHI: "Satoshi",
        UBUNTU_MONO: "Ubuntu Mono",
    }[font]


class FontSelection(WornAfterRestart):
    def __init__(self, preference: FontPreference) -> None:
        super().__init__(preference, FONTS, font_label)
