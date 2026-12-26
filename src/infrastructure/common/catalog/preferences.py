"""Persisted scalar preferences — the file side of the preference ports.

Small user choices that aren't part of the app catalog (whose ``.desktop`` files
are handled in :mod:`app_config`) live in a single JSON file under the same
cross-platform config root, as plain key→value JSON.
"""

import json
import logging
import os
from pathlib import Path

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
from domain.menu.palette import TILE_COLORS
from domain.provisioning.library_arrangement import LibraryPreference
from domain.shell.background_hint import BackgroundHintMemory
from domain.system.actions import POWER_ACTIONS, SLEEP
from domain.system.clock_display import ClockOption, ClockPreference
from domain.system.power_preference import PowerPreference

from infrastructure.common.catalog.app_config import config_root

logger = logging.getLogger(__name__)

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


class DesktopPowerPreference(PowerPreference):
    """Persists the default power action in ``<config>/preferences.json``."""

    def default(self) -> str:
        value = _read().get(_POWER_DEFAULT_KEY)
        # Guard against a hand-edited or stale value naming a non-power action.
        return value if value in POWER_ACTIONS else SLEEP

    def set_default(self, action_key: str) -> None:
        if action_key not in POWER_ACTIONS:
            logger.warning("Ignoring non-power default: %r", action_key)
            return
        data = _read()
        data[_POWER_DEFAULT_KEY] = action_key
        _write(data)


class DesktopBackgroundHintMemory(BackgroundHintMemory):
    def was_ever_shown(self) -> bool:
        return bool(_read().get(_BACKGROUND_HINT_KEY))

    def mark_shown(self) -> None:
        data = _read()
        data[_BACKGROUND_HINT_KEY] = True
        _write(data)


class DesktopDisplayPreference(DisplayPreference):
    def preferred(self) -> str | None:
        value = _read().get(_DISPLAY_KEY)
        return value if isinstance(value, str) and value else None

    def set_preferred(self, display_id: str | None) -> None:
        data = _read()
        if display_id is None:
            data.pop(_DISPLAY_KEY, None)
        else:
            data[_DISPLAY_KEY] = display_id
        _write(data)


class DesktopOutputPreference(OutputPreference):
    def preferred(self) -> AudioOutput | None:
        data = _read()
        output_id = data.get(_AUDIO_OUTPUT_KEY)
        if not isinstance(output_id, str) or not output_id:
            return None
        label = data.get(_AUDIO_OUTPUT_LABEL_KEY)
        return AudioOutput(output_id, label if isinstance(label, str) and label else output_id)

    def set_preferred(self, output: AudioOutput | None) -> None:
        data = _read()
        if output is None:
            data.pop(_AUDIO_OUTPUT_KEY, None)
            data.pop(_AUDIO_OUTPUT_LABEL_KEY, None)
        else:
            data[_AUDIO_OUTPUT_KEY] = output.id
            data[_AUDIO_OUTPUT_LABEL_KEY] = output.label
        _write(data)


class DesktopBorrowedOutputMemory(BorrowedOutputMemory):
    def borrowed_from_system(self) -> str | None:
        value = _read().get(_BORROWED_AUDIO_OUTPUT_KEY)
        return value if isinstance(value, str) and value else None

    def remember_borrowed_from_system(self, output_id: str | None) -> None:
        data = _read()
        if output_id is None:
            data.pop(_BORROWED_AUDIO_OUTPUT_KEY, None)
        else:
            data[_BORROWED_AUDIO_OUTPUT_KEY] = output_id
        _write(data)


_RENAMED_THEMES = {"liquid_glass": GLASS}


class DesktopThemePreference(ThemePreference):
    def chosen(self) -> str:
        stored = _read().get(_THEME_KEY)
        theme = _RENAMED_THEMES.get(stored, stored)
        return theme if theme in THEMES else SIMPLE

    def set_chosen(self, theme: str) -> None:
        data = _read()
        data[_THEME_KEY] = theme
        _write(data)


class DesktopAccentPreference(AccentPreference):
    def chosen(self) -> str:
        accent = _read().get(_ACCENT_KEY)
        return accent if accent in NAMED_ACCENTS or accent in TILE_COLORS else SYSTEM_ACCENT

    def set_chosen(self, accent: str) -> None:
        data = _read()
        data[_ACCENT_KEY] = accent
        _write(data)


class DesktopRoundnessPreference(RoundnessPreference):
    def chosen(self) -> Roundness:
        stored = _read().get(_ROUNDNESS_KEY)
        return Roundness(stored) if type(stored) is int and stored in tuple(Roundness) else Roundness.MAXIMAL

    def set_chosen(self, roundness: Roundness) -> None:
        data = _read()
        data[_ROUNDNESS_KEY] = int(roundness)
        _write(data)


class DesktopFontPreference(FontPreference):
    def chosen(self) -> str:
        stored = _read().get(_FONT_KEY)
        return stored if stored in FONTS else DEFAULT_FONT

    def set_chosen(self, font: str) -> None:
        data = _read()
        data[_FONT_KEY] = font
        _write(data)


class DesktopInterfaceEffectPreference(InterfaceEffectPreference):
    def chosen(self) -> str:
        stored = _read().get(_INTERFACE_EFFECT_KEY)
        return stored if stored in INTERFACE_EFFECTS else DEFAULT_EFFECT

    def set_chosen(self, effect: str) -> None:
        data = _read()
        data[_INTERFACE_EFFECT_KEY] = effect
        _write(data)


class DesktopInterfaceSizePreference(InterfaceSizePreference):
    def chosen(self) -> str:
        stored = _read().get(_INTERFACE_SIZE_KEY)
        return stored if stored in INTERFACE_SIZES else DEFAULT_INTERFACE_SIZE

    def set_chosen(self, size: str) -> None:
        _store(_INTERFACE_SIZE_KEY, size)


class DesktopLibraryPreference(LibraryPreference):
    def order(self) -> list[str]:
        return _strings(_read().get(_LIBRARY_ORDER_KEY))

    def set_order(self, order: list[str]) -> None:
        data = _read()
        data[_LIBRARY_ORDER_KEY] = order
        _write(data)

    def hidden(self) -> set[str]:
        return set(_strings(_read().get(_HIDDEN_LIBRARIES_KEY)))

    def set_hidden(self, hidden: set[str]) -> None:
        data = _read()
        data[_HIDDEN_LIBRARIES_KEY] = sorted(hidden)
        _write(data)

    def titles_shown(self) -> bool:
        return _read().get(_LIBRARY_TITLES_KEY) is not False

    def set_titles_shown(self, shown: bool) -> None:
        data = _read()
        data[_LIBRARY_TITLES_KEY] = shown
        _write(data)


def _strings(stored: object) -> list[str]:
    return [item for item in stored if isinstance(item, str)] if isinstance(stored, list) else []


class DesktopClockPreference(ClockPreference):
    def is_on(self, option: ClockOption) -> bool:
        return _read().get(_CLOCK_KEY_PREFIX + option) is not False

    def set_on(self, option: ClockOption, on: bool) -> None:
        _store(_CLOCK_KEY_PREFIX + option, on)


class DesktopWallpaperPreference(WallpaperPreference):
    def source(self) -> WallpaperSource:
        stored = _read().get(_WALLPAPER_SOURCE_KEY)
        return WallpaperSource(stored) if stored in tuple(WallpaperSource) else DEFAULT_WALLPAPER_SOURCE

    def set_source(self, source: WallpaperSource) -> None:
        data = _read()
        data[_WALLPAPER_SOURCE_KEY] = str(source)
        _write(data)

    def own_picture(self) -> str | None:
        return _stored_text(_OWN_WALLPAPER_KEY)

    def set_own_picture(self, path: str) -> None:
        _store(_OWN_WALLPAPER_KEY, path)

    def own_video(self) -> str | None:
        return _stored_text(_OWN_VIDEO_WALLPAPER_KEY)

    def set_own_video(self, path: str) -> None:
        _store(_OWN_VIDEO_WALLPAPER_KEY, path)

    def animation(self) -> Animation:
        stored = _read().get(_WALLPAPER_ANIMATION_KEY)
        return Animation(stored) if stored in tuple(Animation) else Animation.DRIFTING_LIGHTS

    def set_animation(self, animation: Animation) -> None:
        data = _read()
        data[_WALLPAPER_ANIMATION_KEY] = str(animation)
        _write(data)

    def animation_palette(self, animation: Animation) -> Palette | None:
        stored = _read().get(_WALLPAPER_PALETTES_KEY, {})
        hexes = stored.get(str(animation)) if isinstance(stored, dict) else None
        if not isinstance(hexes, list) or len(hexes) != COLOR_COUNT:
            return None
        colors = [from_hex(text) if isinstance(text, str) else None for text in hexes]
        return None if None in colors else palette_from(colors)

    def set_animation_palette(self, animation: Animation, palette: Palette | None) -> None:
        data = _read()
        palettes = data.get(_WALLPAPER_PALETTES_KEY)
        palettes = palettes if isinstance(palettes, dict) else {}
        if palette is None:
            palettes.pop(str(animation), None)
        else:
            palettes[str(animation)] = [to_hex(color) for color in palette.colors]
        data[_WALLPAPER_PALETTES_KEY] = palettes
        _write(data)

    def palette_folder(self, animation: Animation) -> str | None:
        stored = _read().get(_WALLPAPER_PALETTE_FOLDERS_KEY)
        folder = stored.get(str(animation)) if isinstance(stored, dict) else None
        return folder if isinstance(folder, str) and folder else None

    def set_palette_folder(self, animation: Animation, folder: str) -> None:
        data = _read()
        folders = data.get(_WALLPAPER_PALETTE_FOLDERS_KEY)
        folders = folders if isinstance(folders, dict) else {}
        folders[str(animation)] = folder
        data[_WALLPAPER_PALETTE_FOLDERS_KEY] = folders
        _write(data)

    def animation_tuning(self, animation: Animation) -> Tuning:
        stored = _read().get(_WALLPAPER_TUNINGS_KEY)
        levels = stored.get(str(animation)) if isinstance(stored, dict) else None
        tuning = Tuning()
        for setting in Setting:
            level = levels.get(str(setting)) if isinstance(levels, dict) else None
            if isinstance(level, int) and not isinstance(level, bool):
                tuning = tuning.with_level(setting, level)
        return tuning

    def set_animation_tuning(self, animation: Animation, tuning: Tuning) -> None:
        data = _read()
        tunings = data.get(_WALLPAPER_TUNINGS_KEY)
        tunings = tunings if isinstance(tunings, dict) else {}
        tunings[str(animation)] = {str(setting): level for setting, level in tuning.levels.items()}
        data[_WALLPAPER_TUNINGS_KEY] = tunings
        _write(data)


class DesktopBackgroundSoundPreference(BackgroundSoundPreference):
    def source(self) -> SoundSource:
        stored = _read().get(_BACKGROUND_SOUND_SOURCE_KEY)
        return SoundSource(stored) if stored in tuple(SoundSource) else DEFAULT_SOURCE

    def set_source(self, source: SoundSource) -> None:
        _store(_BACKGROUND_SOUND_SOURCE_KEY, str(source))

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
        stored = _read().get(_BACKGROUND_SOUND_PLAYBACK_KEY)
        if not isinstance(stored, dict):
            return None
        path, position = stored.get("path"), stored.get("position_ms")
        if not (isinstance(path, str) and path and type(position) is int and position >= 0):
            return None
        return PlaybackPoint(path, position)

    def set_playback_point(self, point: PlaybackPoint) -> None:
        data = _read()
        data[_BACKGROUND_SOUND_PLAYBACK_KEY] = {"path": point.path, "position_ms": point.position_ms}
        _write(data)


def _stored_text(key: str) -> str | None:
    stored = _read().get(key)
    return stored if isinstance(stored, str) and stored else None


def _store(key: str, value: str | int) -> None:
    data = _read()
    data[key] = value
    _write(data)
