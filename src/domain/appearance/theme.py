"""The theme Kasual Desktop wears, and the one it will wear after a restart."""

from domain.appearance.look_choices import LookPreference
from domain.appearance.worn_after_restart import WornAfterRestart
from domain.shared.i18n import translate

SIMPLE = "simple"
GLASS = "glass"
SYSTEM = "system"
THEMES = (SIMPLE, GLASS, SYSTEM)

ThemePreference = LookPreference[str]


def theme_label(theme: str) -> str:
    return {
        SIMPLE: translate("Kasual Desktop", "Simple"),
        GLASS: translate("Kasual Desktop", "Glass"),
        SYSTEM: translate("Kasual Desktop", "System"),
    }[theme]


class ThemeSelection(WornAfterRestart[str]):
    def __init__(self, preference: ThemePreference) -> None:
        super().__init__(preference, THEMES, theme_label)
