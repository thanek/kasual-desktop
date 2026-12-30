"""How both composition roots (`main.py`, `windows_main.py`) dress Kasual Desktop in the look the user chose, and offer it in the settings."""

import os
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from PyQt6.QtWidgets import QApplication

from domain.appearance.accent import AccentSelection, accent_color
from domain.appearance.font import FontSelection
from domain.appearance.interface_effect import InterfaceEffectSelection
from domain.appearance.interface_size import InterfaceSizeSelection
from domain.appearance.roundness import RoundnessSelection
from domain.appearance.settings import AppearanceSettings, SettingsBookmark
from domain.appearance.theme import SYSTEM, ThemeSelection
from domain.appearance.wallpaper import WallpaperSelection
from domain.audio.background_sound import BackgroundSoundSelection
from domain.menu.palette import TILE_COLORS
from domain.shared.confirmation import AskToConfirm
from domain.shared.restart import SessionRestart
from domain.shell.wallpaper import SystemWallpaper
from infrastructure.common.bundled import asset_dir
from infrastructure.common.catalog.preferences import (
    DesktopAccentPreference, DesktopBackgroundSoundPreference, DesktopFontPreference,
    DesktopInterfaceEffectPreference, DesktopRoundnessPreference, DesktopThemePreference,
    DesktopWallpaperPreference,
)
from infrastructure.common.qt.ui import effects, glass, styles
from infrastructure.common.qt.ui.picture_pixels import picture_pixels
from infrastructure.common.qt.ui.system_theme import Family, system_theme
from infrastructure.common.qt.ui.theme import Glass, Theme, theme_named, with_roundness
from infrastructure.common.qt.ui.tv_scaling import scaled_by_the_user
from infrastructure.common.qt.ui.typeface import Typeface

BackdropFor = Callable[[Glass], glass.Backdrop]


class SystemAccent(Protocol):
    def accent(self) -> str | None: ...
    def on_change(self, callback: Callable[[], None]) -> None: ...


@dataclass(frozen=True)
class ChosenLook:
    theme: DesktopThemePreference
    worn_theme: Theme
    accent: DesktopAccentPreference
    roundness: DesktopRoundnessPreference
    font: FontSelection
    system_accent: SystemAccent
    interface_effect: InterfaceEffectSelection


def wear_the_chosen_look(app: QApplication, family: Family, system_accent: SystemAccent,
                         backdrop_for: BackdropFor) -> ChosenLook:
    theme = DesktopThemePreference()
    accent = DesktopAccentPreference()
    roundness = DesktopRoundnessPreference()
    font = FontSelection(DesktopFontPreference(), Typeface(app).wear)
    color = accent_color(accent.chosen(), system_accent.accent())
    return ChosenLook(
        theme=theme,
        worn_theme=_wear_theme(theme.chosen(), family, color, roundness.chosen().scale, backdrop_for),
        accent=accent,
        roundness=roundness,
        font=font,
        system_accent=system_accent,
        interface_effect=InterfaceEffectSelection(DesktopInterfaceEffectPreference(), effects.wear),
    )


def _wear_theme(chosen: str, family: Family, accent: str | None, corner_scale: float,
                backdrop_for: BackdropFor) -> Theme:
    theme = system_theme(family, accent) if chosen == SYSTEM else theme_named(chosen, accent)
    theme = with_roundness(theme, corner_scale)
    styles.use(theme)
    glass.outline_with(theme.rims.plain if theme.rims is not None else None)
    frost_what_lies_behind(theme, backdrop_for)
    return theme


def frost_what_lies_behind(theme: Theme, backdrop_for: BackdropFor) -> None:
    if theme.glass is not None:
        glass.use(backdrop_for(theme.glass))


def appearance_settings(look: ChosenLook, interface_size: InterfaceSizeSelection,
                        system_wallpaper: SystemWallpaper, restart: SessionRestart,
                        ask_to_restart: AskToConfirm, bookmark: SettingsBookmark,
                        ) -> AppearanceSettings:
    accent = AccentSelection(look.accent, TILE_COLORS, restart, ask=ask_to_restart)
    look.system_accent.on_change(accent.system_accent_changed)
    wallpaper = WallpaperSelection(
        DesktopWallpaperPreference(), system_wallpaper, os.path.isfile, picture_pixels)
    return AppearanceSettings(
        restart, bookmark,
        theme=ThemeSelection(look.theme), font=look.font,
        accent=accent, roundness=RoundnessSelection(look.roundness), wallpaper=wallpaper,
        interface_effect=look.interface_effect,
        interface_size=None if scaled_by_the_user() else interface_size)


def background_sound() -> BackgroundSoundSelection:
    return BackgroundSoundSelection(
        DesktopBackgroundSoundPreference(), lambda file: str(asset_dir("sounds") / "bg" / file),
        os.path.isfile)
