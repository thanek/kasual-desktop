"""The theme Kasual Desktop wears, and the one it will wear after a restart."""

from collections.abc import Callable
from typing import Protocol

from domain.shared.choice import Choice
from domain.shared.i18n import translate

SIMPLE = "simple"
LIQUID_GLASS = "liquid_glass"
SYSTEM = "system"
THEMES = (SIMPLE, LIQUID_GLASS, SYSTEM)

AskToConfirm = Callable[[str, Callable[[], None]], None]


class ThemePreference(Protocol):
    def chosen(self) -> str: ...
    def set_chosen(self, theme: str) -> None: ...


class Restart(Protocol):
    def restart(self) -> None: ...


def theme_label(theme: str) -> str:
    return {
        SIMPLE: translate("Kasual Desktop", "Simple"),
        LIQUID_GLASS: translate("Kasual Desktop", "Liquid Glass"),
        SYSTEM: translate("Kasual Desktop", "System"),
    }[theme]


class ThemeSelection:
    def __init__(self, preference: ThemePreference) -> None:
        self._preference = preference
        self._worn = preference.chosen()

    @property
    def worn(self) -> str:
        return self._worn

    def choices(self) -> list[Choice[str]]:
        chosen = self._preference.chosen()
        return [Choice(theme_label(theme), theme, pickable=True, chosen=theme == chosen)
                for theme in THEMES]

    def choose(self, theme: str) -> None:
        self._preference.set_chosen(theme)

    def awaits_restart(self) -> bool:
        return self._preference.chosen() != self._worn
