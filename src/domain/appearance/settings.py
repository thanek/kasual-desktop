"""Kasual Desktop's look as the user sets it: the theme, the font, the accent colour, the corners and the interface size, worn after one restart the user agrees to, and the wallpaper and the button effect, worn at once."""

from typing import Protocol

from domain.appearance.accent import AccentSelection
from domain.appearance.interface_effect import InterfaceEffectSelection
from domain.appearance.interface_size import InterfaceSizeSelection
from domain.appearance.font import FontSelection
from domain.appearance.roundness import RoundnessSelection
from domain.appearance.theme import AskToConfirm, Restart, ThemeSelection
from domain.appearance.wallpaper import WallpaperSelection
from domain.shared.i18n import translate


class _Worn(Protocol):
    def awaits_restart(self) -> bool: ...


class AppearanceSettings:
    def __init__(self, restart: Restart, ask: AskToConfirm, *,
                 theme: ThemeSelection | None = None,
                 font: FontSelection | None = None,
                 accent: AccentSelection | None = None,
                 roundness: RoundnessSelection | None = None,
                 wallpaper: WallpaperSelection | None = None,
                 interface_effect: InterfaceEffectSelection | None = None,
                 interface_size: InterfaceSizeSelection | None = None) -> None:
        self._restart = restart
        self._ask = ask
        self.theme = theme
        self.font = font
        self.accent = accent
        self.roundness = roundness
        self.wallpaper = wallpaper
        self.interface_effect = interface_effect
        self.interface_size = interface_size

    def _parts(self) -> list[_Worn]:
        parts = (self.theme, self.font, self.accent, self.roundness, self.interface_size)
        return [part for part in parts if part is not None]

    def offer_restart(self) -> None:
        if any(part.awaits_restart() for part in self._parts()):
            self._ask(translate(
                "Kasual Desktop",
                "The new look will be worn after a restart. Restart Kasual Desktop now?"),
                self._restart.restart)
