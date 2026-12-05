"""The theme Kasual Desktop wears, and wearing another one, or the system's changed look, after a restart the user agrees to."""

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
    def __init__(self, preference: ThemePreference, restart: Restart, ask: AskToConfirm) -> None:
        self._preference = preference
        self._restart = restart
        self._ask = ask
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
            self._offer_restart(translate(
                "Kasual Desktop",
                "The new theme will be worn after a restart. Restart Kasual Desktop now?"))

    def system_look_changed(self) -> None:
        if self._worn == SYSTEM == self._preference.chosen():
            self._offer_restart(translate(
                "Kasual Desktop",
                "The system's look has changed. Restart Kasual Desktop now to follow it?"))

    def _offer_restart(self, question: str) -> None:
        self._ask(question, self._restart.restart)
