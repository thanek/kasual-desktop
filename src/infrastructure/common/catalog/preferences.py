"""Persisted scalar preferences — the file side of the preference ports.

Small user choices that aren't part of the app catalog (whose ``.desktop`` files
are handled in :mod:`app_config`) live in a single JSON file under the same
cross-platform config root, as plain key→value JSON.
"""

import json
import logging
import os
from collections.abc import Iterable
from pathlib import Path
from typing import TypeVar

from domain.appearance.animation_tuning import Setting, Tuning
from domain.appearance.palette import COLOR_COUNT, Palette, from_hex, palette_from, to_hex
from domain.appearance.accent import NAMED_ACCENTS, SYSTEM_ACCENT, AccentPreference
from domain.appearance.interface_effect import DEFAULT_EFFECT, INTERFACE_EFFECTS, InterfaceEffectPreference
from domain.appearance.interface_size import DEFAULT_INTERFACE_SIZE, INTERFACE_SIZES, InterfaceSizePreference
from domain.appearance.font import DEFAULT_FONT, FONTS, FontPreference
from domain.appearance.roundness import Roundness, RoundnessPreference
from domain.appearance.theme import GLASS, SIMPLE, THEMES, ThemePreference
from domain.appearance.wallpaper import DEFAULT_WALLPAPER_SOURCE, Animation, WallpaperPreference, WallpaperSource
from domain.audio.background_sound import (
    DEFAULT_LIBRARY_SOUND, DEFAULT_SOURCE, DEFAULT_VOLUME, FULL_VOLUME, SILENT,
    BackgroundSoundPreference, PlaybackPoint, SoundSource,
)
from domain.audio.kasual_output import BorrowedOutputMemory, OutputPreference
from domain.audio.output import AudioOutput
from domain.display.display import DisplayPreference
from domain.input.own_shortcut import shortcut_from, stored_name
from domain.input.recall_shortcut import DEFAULT_TRIGGER, RecallShortcutPreference
from domain.input.vocabulary import Shortcut, TileTrigger, tile_trigger_from
from domain.menu.palette import TILE_COLORS
from domain.provisioning.library_arrangement import LibraryPreference
from domain.provisioning.library_shortcuts import LibraryShortcutPreference
from domain.shell.background_hint import BackgroundHintMemory
from domain.system.actions import POWER_ACTIONS, SLEEP
from domain.system.clock_display import ClockOption, ClockPreference
from domain.system.power_preference import PowerPreference
from domain.updates.watch import UpdateMemory

from infrastructure.common.catalog.app_config import config_root

logger = logging.getLogger(__name__)

_Option = TypeVar("_Option")

_POWER_DEFAULT_KEY = "power_default"
_BACKGROUND_HINT_KEY = "background_hint_shown"
_DISPLAY_KEY = "display"
_AUDIO_OUTPUT_KEY = "audio_output"
_AUDIO_OUTPUT_LABEL_KEY = "audio_output_label"
_BORROWED_AUDIO_OUTPUT_KEY = "audio_output_borrowed_from_system"
_THEME_KEY = "theme"
_ACCENT_KEY = "accent"
_ROUNDNESS_KEY = "roundness"
_FONT_KEY = "font"
_INTERFACE_EFFECT_KEY = "interface_effect"
_INTERFACE_SIZE_KEY = "interface_size"
_LIBRARY_ORDER_KEY = "library_order"
_HIDDEN_LIBRARIES_KEY = "hidden_libraries"
_LIBRARY_TITLES_KEY = "library_titles"
_CLOCK_KEY_PREFIX = "clock_"
_RECALL_SHORTCUT_KEY = "recall_shortcut"
_LIBRARY_SHORTCUTS_KEY = "library_recall_shortcuts"
_UPDATE_NOTICES_KEY = "update_notices"
_UPDATE_CHECKED_AT_KEY = "update_checked_at"
_UPDATE_LATEST_KEY = "update_latest"
_UPDATE_ANNOUNCED_KEY = "update_announced"
_WALLPAPER_SOURCE_KEY = "wallpaper"
_OWN_WALLPAPER_KEY = "own_wallpaper"
_OWN_VIDEO_WALLPAPER_KEY = "own_video_wallpaper"
_WALLPAPER_ANIMATION_KEY = "wallpaper_animation"
_WALLPAPER_PALETTES_KEY = "wallpaper_palettes"
_WALLPAPER_PALETTE_FOLDERS_KEY = "wallpaper_palette_folders"
_WALLPAPER_TUNINGS_KEY = "wallpaper_tunings"
_BACKGROUND_SOUND_SOURCE_KEY = "background_sound"
_LIBRARY_BACKGROUND_SOUND_KEY = "library_background_sound"
_OWN_BACKGROUND_SOUND_KEY = "own_background_sound"
_BACKGROUND_SOUND_VOLUME_KEY = "background_sound_volume"
_BACKGROUND_SOUND_PLAYBACK_KEY = "background_sound_playback"


def _preferences_file() -> Path:
    return config_root() / "preferences.json"


def _read() -> dict:
    try:
        return json.loads(_preferences_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        # Missing or corrupt file → no stored preferences yet.
        return {}


def _write(data: dict) -> None:
    path = _preferences_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        _replace_whole(path.resolve(), json.dumps(data, indent=2))
    except OSError as exc:
        logger.error("Cannot write preferences %s: %s", path, exc)


def _replace_whole(path: Path, text: str) -> None:
    unfinished = path.with_name(path.name + ".tmp")
    unfinished.write_text(text, encoding="utf-8")
    os.replace(unfinished, path)


def _store(key: str, value: object) -> None:
    _write(_read() | {key: value})


def _store_or_forget(key: str, value: object | None) -> None:
    if value is None:
        _forget(key)
    else:
        _store(key, value)


def _forget(*keys: str) -> None:
    _write({key: value for key, value in _read().items() if key not in keys})


def _one_of(options: Iterable[_Option], key: str, default: _Option) -> _Option:
    stored = _read().get(key)
    return next((option for option in options if option == stored), default)


def _stored_text(key: str) -> str | None:
    stored = _read().get(key)
    return stored if isinstance(stored, str) and stored else None


def _stored_strings(key: str) -> list[str]:
    stored = _read().get(key)
    return [item for item in stored if isinstance(item, str)] if isinstance(stored, list) else []


def _stored_mapping(key: str) -> dict:
    stored = _read().get(key)
    return stored if isinstance(stored, dict) else {}


class DesktopPowerPreference(PowerPreference):
    """Persists the default power action in ``<config>/preferences.json``."""

    def default(self) -> str:
        return _one_of(POWER_ACTIONS, _POWER_DEFAULT_KEY, SLEEP)

    def set_default(self, action_key: str) -> None:
        if action_key not in POWER_ACTIONS:
            logger.warning("Ignoring non-power default: %r", action_key)
            return
        _store(_POWER_DEFAULT_KEY, action_key)


class DesktopBackgroundHintMemory(BackgroundHintMemory):
    def was_ever_shown(self) -> bool:
        return bool(_read().get(_BACKGROUND_HINT_KEY))

    def mark_shown(self) -> None:
        _store(_BACKGROUND_HINT_KEY, True)

    def forget(self) -> None:
        _forget(_BACKGROUND_HINT_KEY)


class DesktopDisplayPreference(DisplayPreference):
    def preferred(self) -> str | None:
        return _stored_text(_DISPLAY_KEY)

    def set_preferred(self, display_id: str | None) -> None:
        _store_or_forget(_DISPLAY_KEY, display_id)


class DesktopOutputPreference(OutputPreference):
    def preferred(self) -> AudioOutput | None:
        output_id = _stored_text(_AUDIO_OUTPUT_KEY)
        if output_id is None:
            return None
        return AudioOutput(output_id, _stored_text(_AUDIO_OUTPUT_LABEL_KEY) or output_id)

    def set_preferred(self, output: AudioOutput | None) -> None:
        if output is None:
            _forget(_AUDIO_OUTPUT_KEY, _AUDIO_OUTPUT_LABEL_KEY)
        else:
            _write(_read() | {_AUDIO_OUTPUT_KEY: output.id, _AUDIO_OUTPUT_LABEL_KEY: output.label})


class DesktopBorrowedOutputMemory(BorrowedOutputMemory):
    def borrowed_from_system(self) -> str | None:
        return _stored_text(_BORROWED_AUDIO_OUTPUT_KEY)

    def remember_borrowed_from_system(self, output_id: str | None) -> None:
        _store_or_forget(_BORROWED_AUDIO_OUTPUT_KEY, output_id)


_RENAMED_THEMES = {"liquid_glass": GLASS}


class DesktopThemePreference(ThemePreference):
    def chosen(self) -> str:
        theme = _one_of((*THEMES, *_RENAMED_THEMES), _THEME_KEY, SIMPLE)
        return _RENAMED_THEMES.get(theme, theme)

    def set_chosen(self, theme: str) -> None:
        _store(_THEME_KEY, theme)


class DesktopAccentPreference(AccentPreference):
    def chosen(self) -> str:
        return _one_of((*NAMED_ACCENTS, *TILE_COLORS), _ACCENT_KEY, SYSTEM_ACCENT)

    def set_chosen(self, accent: str) -> None:
        _store(_ACCENT_KEY, accent)


class DesktopRoundnessPreference(RoundnessPreference):
    def chosen(self) -> Roundness:
        stored = _read().get(_ROUNDNESS_KEY)
        return Roundness(stored) if type(stored) is int and stored in tuple(Roundness) else Roundness.MAXIMAL

    def set_chosen(self, roundness: Roundness) -> None:
        _store(_ROUNDNESS_KEY, int(roundness))


class DesktopFontPreference(FontPreference):
    def chosen(self) -> str:
        return _one_of(FONTS, _FONT_KEY, DEFAULT_FONT)

    def set_chosen(self, font: str) -> None:
        _store(_FONT_KEY, font)


class DesktopInterfaceEffectPreference(InterfaceEffectPreference):
    def chosen(self) -> str:
        return _one_of(INTERFACE_EFFECTS, _INTERFACE_EFFECT_KEY, DEFAULT_EFFECT)

    def set_chosen(self, effect: str) -> None:
        _store(_INTERFACE_EFFECT_KEY, effect)


class DesktopInterfaceSizePreference(InterfaceSizePreference):
    def chosen(self) -> str:
        return _one_of(INTERFACE_SIZES, _INTERFACE_SIZE_KEY, DEFAULT_INTERFACE_SIZE)

    def set_chosen(self, size: str) -> None:
        _store(_INTERFACE_SIZE_KEY, size)


class DesktopLibraryPreference(LibraryPreference):
    def order(self) -> list[str]:
        return _stored_strings(_LIBRARY_ORDER_KEY)

    def set_order(self, order: list[str]) -> None:
        _store(_LIBRARY_ORDER_KEY, order)

    def hidden(self) -> set[str]:
        return set(_stored_strings(_HIDDEN_LIBRARIES_KEY))

    def set_hidden(self, hidden: set[str]) -> None:
        _store(_HIDDEN_LIBRARIES_KEY, sorted(hidden))

    def titles_shown(self) -> bool:
        return _read().get(_LIBRARY_TITLES_KEY) is not False

    def set_titles_shown(self, shown: bool) -> None:
        _store(_LIBRARY_TITLES_KEY, shown)


class DesktopClockPreference(ClockPreference):
    def is_on(self, option: ClockOption) -> bool:
        return _read().get(_CLOCK_KEY_PREFIX + option) is not False

    def set_on(self, option: ClockOption, on: bool) -> None:
        _store(_CLOCK_KEY_PREFIX + option, on)


class DesktopRecallShortcutPreference(RecallShortcutPreference):
    def chosen(self) -> Shortcut:
        return shortcut_from(_read().get(_RECALL_SHORTCUT_KEY)) or DEFAULT_TRIGGER

    def set_chosen(self, shortcut: Shortcut) -> None:
        _store(_RECALL_SHORTCUT_KEY, stored_name(shortcut))


class DesktopLibraryShortcutPreference(LibraryShortcutPreference):
    def chosen(self) -> dict[str, TileTrigger]:
        return {library: tile_trigger_from(trigger)
                for library, trigger in _stored_mapping(_LIBRARY_SHORTCUTS_KEY).items()}

    def set_chosen(self, triggers: dict[str, TileTrigger]) -> None:
        _store(_LIBRARY_SHORTCUTS_KEY, triggers)


class DesktopUpdateMemory(UpdateMemory):
    def is_enabled(self) -> bool:
        return _read().get(_UPDATE_NOTICES_KEY) is not False

    def set_enabled(self, enabled: bool) -> None:
        _store(_UPDATE_NOTICES_KEY, enabled)

    def checked_at(self) -> float | None:
        stored = _read().get(_UPDATE_CHECKED_AT_KEY)
        return stored if isinstance(stored, int | float) else None

    def latest(self) -> str | None:
        return _stored_text(_UPDATE_LATEST_KEY)

    def remember_check(self, at: float, latest: str) -> None:
        _write(_read() | {_UPDATE_CHECKED_AT_KEY: at, _UPDATE_LATEST_KEY: latest})

    def announced(self) -> str | None:
        return _stored_text(_UPDATE_ANNOUNCED_KEY)

    def set_announced(self, version: str) -> None:
        _store(_UPDATE_ANNOUNCED_KEY, version)


class DesktopWallpaperPreference(WallpaperPreference):
    def source(self) -> WallpaperSource:
        return _one_of(WallpaperSource, _WALLPAPER_SOURCE_KEY, DEFAULT_WALLPAPER_SOURCE)

    def set_source(self, source: WallpaperSource) -> None:
        _store(_WALLPAPER_SOURCE_KEY, source)

    def own_picture(self) -> str | None:
        return _stored_text(_OWN_WALLPAPER_KEY)

    def set_own_picture(self, path: str) -> None:
        _store(_OWN_WALLPAPER_KEY, path)

    def own_video(self) -> str | None:
        return _stored_text(_OWN_VIDEO_WALLPAPER_KEY)

    def set_own_video(self, path: str) -> None:
        _store(_OWN_VIDEO_WALLPAPER_KEY, path)

    def animation(self) -> Animation:
        return _one_of(Animation, _WALLPAPER_ANIMATION_KEY, Animation.DRIFTING_LIGHTS)

    def set_animation(self, animation: Animation) -> None:
        _store(_WALLPAPER_ANIMATION_KEY, animation)

    def animation_palette(self, animation: Animation) -> Palette | None:
        hexes = _stored_mapping(_WALLPAPER_PALETTES_KEY).get(animation)
        if not isinstance(hexes, list) or len(hexes) != COLOR_COUNT:
            return None
        colors = [from_hex(text) if isinstance(text, str) else None for text in hexes]
        return None if None in colors else palette_from(colors)

    def set_animation_palette(self, animation: Animation, palette: Palette | None) -> None:
        palettes = _stored_mapping(_WALLPAPER_PALETTES_KEY)
        if palette is None:
            palettes.pop(animation, None)
        else:
            palettes[animation] = [to_hex(color) for color in palette.colors]
        _store(_WALLPAPER_PALETTES_KEY, palettes)

    def palette_folder(self, animation: Animation) -> str | None:
        folder = _stored_mapping(_WALLPAPER_PALETTE_FOLDERS_KEY).get(animation)
        return folder if isinstance(folder, str) and folder else None

    def set_palette_folder(self, animation: Animation, folder: str) -> None:
        folders = _stored_mapping(_WALLPAPER_PALETTE_FOLDERS_KEY)
        _store(_WALLPAPER_PALETTE_FOLDERS_KEY, folders | {animation: folder})

    def animation_tuning(self, animation: Animation) -> Tuning:
        levels = _stored_mapping(_WALLPAPER_TUNINGS_KEY).get(animation)
        tuning = Tuning()
        for setting in Setting:
            level = levels.get(setting) if isinstance(levels, dict) else None
            if isinstance(level, int) and not isinstance(level, bool):
                tuning = tuning.with_level(setting, level)
        return tuning

    def set_animation_tuning(self, animation: Animation, tuning: Tuning) -> None:
        tunings = _stored_mapping(_WALLPAPER_TUNINGS_KEY)
        _store(_WALLPAPER_TUNINGS_KEY, tunings | {animation: dict(tuning.levels)})


class DesktopBackgroundSoundPreference(BackgroundSoundPreference):
    def source(self) -> SoundSource:
        return _one_of(SoundSource, _BACKGROUND_SOUND_SOURCE_KEY, DEFAULT_SOURCE)

    def set_source(self, source: SoundSource) -> None:
        _store(_BACKGROUND_SOUND_SOURCE_KEY, source)

    def library_sound(self) -> str:
        return _stored_text(_LIBRARY_BACKGROUND_SOUND_KEY) or DEFAULT_LIBRARY_SOUND.file

    def set_library_sound(self, file: str) -> None:
        _store(_LIBRARY_BACKGROUND_SOUND_KEY, file)

    def own_sound(self) -> str | None:
        return _stored_text(_OWN_BACKGROUND_SOUND_KEY)

    def set_own_sound(self, path: str) -> None:
        _store(_OWN_BACKGROUND_SOUND_KEY, path)

    def volume(self) -> int:
        stored = _read().get(_BACKGROUND_SOUND_VOLUME_KEY)
        return stored if type(stored) is int and SILENT <= stored <= FULL_VOLUME else DEFAULT_VOLUME

    def set_volume(self, volume: int) -> None:
        _store(_BACKGROUND_SOUND_VOLUME_KEY, volume)

    def playback_point(self) -> PlaybackPoint | None:
        stored = _stored_mapping(_BACKGROUND_SOUND_PLAYBACK_KEY)
        path, position = stored.get("path"), stored.get("position_ms")
        if not (isinstance(path, str) and path and type(position) is int and position >= 0):
            return None
        return PlaybackPoint(path, position)

    def set_playback_point(self, point: PlaybackPoint) -> None:
        _store(_BACKGROUND_SOUND_PLAYBACK_KEY, {"path": point.path, "position_ms": point.position_ms})
