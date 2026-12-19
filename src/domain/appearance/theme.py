"""The theme Kasual Desktop wears, and the one it will wear after a restart."""

from collections.abc import Callable
from typing import Protocol

from domain.appearance.look_choices import LookPreference
from domain.appearance.worn_after_restart import WornAfterRestart
from domain.shared.i18n import translate

SIMPLE = "simple"
GLASS = "glass"
SYSTEM = "system"
THEMES = (SIMPLE, GLASS, SYSTEM)

AskToConfirm = Callable[[str, Callable[[], None]], None]

ThemePreference = LookPreference


class Restart(Protocol):
    def restart(self) -> None: ...


def theme_label(theme: str) -> str:
    return {
        SIMPLE: translate("Kasual Desktop", "Simple"),
        GLASS: translate("Kasual Desktop", "Glass"),
        SYSTEM: translate("Kasual Desktop", "System"),
    }[theme]


class ThemeSelection(WornAfterRestart):
    def __init__(self, preference: ThemePreference) -> None:
        super().__init__(preference, THEMES, theme_label)
