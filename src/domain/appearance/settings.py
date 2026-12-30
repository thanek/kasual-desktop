"""Kasual Desktop's look as the user sets it: the theme, the accent colour, the corners and the interface size, worn by restarting back to the same place in the settings, and the wallpaper, the button effect and the font, worn at once."""

from dataclasses import dataclass
from typing import Protocol

from domain.appearance.accent import AccentSelection
from domain.appearance.interface_effect import InterfaceEffectSelection
from domain.appearance.interface_size import InterfaceSizeSelection
from domain.appearance.font import FontSelection
from domain.appearance.roundness import RoundnessSelection
from domain.appearance.theme import ThemeSelection
from domain.appearance.wallpaper import WallpaperSelection
from domain.shared.restart import SessionRestart


@dataclass(frozen=True)
class SettingsPlace:
    section: int
    row: int


class SettingsBookmark(Protocol):
    def keep(self, place: SettingsPlace) -> None: ...
    def take(self) -> SettingsPlace | None: ...


class _Worn(Protocol):
    def awaits_restart(self) -> bool: ...


class AppearanceSettings:
    def __init__(self, restart: SessionRestart, bookmark: SettingsBookmark, *,
                 theme: ThemeSelection | None = None,
                 font: FontSelection | None = None,
                 accent: AccentSelection | None = None,
                 roundness: RoundnessSelection | None = None,
                 wallpaper: WallpaperSelection | None = None,
                 interface_effect: InterfaceEffectSelection | None = None,
                 interface_size: InterfaceSizeSelection | None = None) -> None:
        self._restart = restart
        self._bookmark = bookmark
        self.theme = theme
        self.font = font
        self.accent = accent
        self.roundness = roundness
        self.wallpaper = wallpaper
        self.interface_effect = interface_effect
        self.interface_size = interface_size

    def _parts(self) -> list[_Worn]:
        parts = (self.theme, self.accent, self.roundness, self.interface_size)
        return [part for part in parts if part is not None]

    def wear_by_restarting_back_to(self, place: SettingsPlace) -> None:
        if any(part.awaits_restart() for part in self._parts()):
            self._bookmark.keep(place)
            self._restart.restart()
