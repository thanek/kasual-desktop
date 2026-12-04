"""The theme Kasual Desktop wears, and switching to another one at the next start."""

from typing import Protocol

from domain.shared.choice import Choice
from domain.shared.i18n import translate

SIMPLE = "simple"
LIQUID_GLASS = "liquid_glass"
THEMES = (SIMPLE, LIQUID_GLASS)


class ThemePreference(Protocol):
    def chosen(self) -> str: ...
    def set_chosen(self, theme: str) -> None: ...


class ThemeRelaunch(Protocol):
    def relaunch_into_another_theme(self) -> None: ...


def theme_label(theme: str) -> str:
    return {
        SIMPLE: translate("Kasual Desktop", "Simple"),
        LIQUID_GLASS: translate("Kasual Desktop", "Liquid Glass"),
    }[theme]


class ThemeSelection:
    def __init__(self, preference: ThemePreference, relaunch: ThemeRelaunch) -> None:
        self._preference = preference
        self._relaunch = relaunch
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
        if theme != self._worn:
            self._relaunch.relaunch_into_another_theme()
