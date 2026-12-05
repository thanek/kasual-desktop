"""The accent colour Kasual Desktop wears: the desktop environment's own, Kasual Desktop's default or one from the palette, worn after a restart the user agrees to."""

from collections.abc import Sequence
from typing import Protocol

from domain.appearance.theme import AskToConfirm, Restart
from domain.menu.palette import palette_label
from domain.shared.i18n import translate

SYSTEM_ACCENT = "system"
DEFAULT_ACCENT = "default"
DEFAULT_ACCENT_COLOR = "#88c0d0"
NAMED_ACCENTS = (SYSTEM_ACCENT, DEFAULT_ACCENT)


class AccentPreference(Protocol):
    def chosen(self) -> str: ...
    def set_chosen(self, accent: str) -> None: ...


def accent_color(accent: str, system_accent: str | None) -> str | None:
    return {SYSTEM_ACCENT: system_accent, DEFAULT_ACCENT: DEFAULT_ACCENT_COLOR}.get(accent, accent)


def accent_label(accent: str) -> str:
    return {
        SYSTEM_ACCENT: translate("Kasual Desktop", "System"),
        DEFAULT_ACCENT: translate("Kasual Desktop", "Default"),
    }.get(accent) or palette_label(accent)


class AccentSelection:
    def __init__(self, preference: AccentPreference, palette: Sequence[str],
                 restart: Restart, ask: AskToConfirm) -> None:
        self._preference = preference
        self._palette = tuple(palette)
        self._restart = restart
        self._ask = ask
        self._worn = preference.chosen()

    @property
    def worn(self) -> str:
        return self._worn

    @property
    def palette(self) -> tuple[str, ...]:
        return self._palette

    def chosen(self) -> str:
        return self._preference.chosen()

    def choose(self, accent: str) -> None:
        self._preference.set_chosen(accent)
        if accent != self._worn:
            self._offer_restart(translate(
                "Kasual Desktop",
                "The new accent colour will be worn after a restart. Restart Kasual Desktop now?"))

    def system_accent_changed(self) -> None:
        if self._worn == SYSTEM_ACCENT == self._preference.chosen():
            self._offer_restart(translate(
                "Kasual Desktop",
                "The system's look has changed. Restart Kasual Desktop now to follow it?"))

    def _offer_restart(self, question: str) -> None:
        self._ask(question, self._restart.restart)
