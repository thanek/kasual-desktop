"""The accent colour Kasual Desktop wears: the desktop environment's own, Kasual Desktop's default or one from the palette, worn after a restart the user agrees to."""

from collections.abc import Sequence

from domain.appearance.look_choices import LookPreference
from domain.appearance.worn_after_restart import WornAfterRestart
from domain.menu.palette import palette_label
from domain.shared.confirmation import AskToConfirm
from domain.shared.i18n import translate
from domain.shared.restart import SessionRestart

SYSTEM_ACCENT = "system"
DEFAULT_ACCENT = "default"
DEFAULT_ACCENT_COLOR = "#88c0d0"
NAMED_ACCENTS = (SYSTEM_ACCENT, DEFAULT_ACCENT)

AccentPreference = LookPreference[str]


def accent_color(accent: str, system_accent: str | None) -> str | None:
    return {SYSTEM_ACCENT: system_accent, DEFAULT_ACCENT: DEFAULT_ACCENT_COLOR}.get(accent, accent)


def accent_label(accent: str) -> str:
    return {
        SYSTEM_ACCENT: translate("Kasual Desktop", "System"),
        DEFAULT_ACCENT: translate("Kasual Desktop", "Default"),
    }.get(accent) or palette_label(accent)


class AccentSelection(WornAfterRestart[str]):
    def __init__(self, preference: AccentPreference, palette: Sequence[str],
                 restart: SessionRestart, ask: AskToConfirm) -> None:
        super().__init__(preference, (*NAMED_ACCENTS, *palette), accent_label)
        self.palette = tuple(palette)
        self._restart = restart
        self._ask = ask

    def system_accent_changed(self) -> None:
        if self.worn == SYSTEM_ACCENT == self.chosen():
            self._ask(translate(
                "Kasual Desktop",
                "The system's look has changed. Restart Kasual Desktop now to follow it?"),
                self._restart.restart)
