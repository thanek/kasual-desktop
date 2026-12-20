"""The wallpaper Kasual Desktop shows: the system's own, a picture or a video the user picked or one of its animations in colours and at a pace the user can change, worn at once."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePath
from typing import Protocol

from domain.appearance.animation_tuning import Setting, Tuning
from domain.appearance.palette import Palette, Rgb, palette_of
from domain.shared.choice import Choice
from domain.shared.i18n import translate
from domain.shell.wallpaper import SystemWallpaper, Wallpaper


class WallpaperSource(StrEnum):
    SYSTEM = "system"
    OWN = "own"
    VIDEO = "video"
    ANIMATED = "animated"


class Animation(StrEnum):
    DRIFTING_LIGHTS = "drifting_lights"
    LIGHT_WAVES = "light_waves"
    NEBULA = "nebula"


WallpaperChoice = WallpaperSource | Animation

SETTINGS: dict[Animation, tuple[Setting, ...]] = {
    Animation.DRIFTING_LIGHTS: (Setting.SPEED, Setting.SIZE, Setting.GLOW),
    Animation.LIGHT_WAVES: (Setting.SPEED, Setting.WAVES, Setting.GLOW, Setting.SPARKLES),
    Animation.NEBULA: (Setting.SPEED, Setting.SIZE, Setting.SWIRL, Setting.CONTRAST)}

DEFAULT_WALLPAPER_SOURCE = WallpaperSource.ANIMATED


@dataclass(frozen=True)
class AnimatedWallpaper:
    animation: Animation
    palette: Palette
    still: Wallpaper | None
    tuning: Tuning = Tuning()


@dataclass(frozen=True)
class VideoWallpaper:
    video_path: str
    still: Wallpaper | None


AnyWallpaper = Wallpaper | AnimatedWallpaper | VideoWallpaper


class WornWallpaper(Protocol):
    def current(self) -> AnyWallpaper | None: ...


class WallpaperPreference(Protocol):
    def source(self) -> WallpaperSource: ...
    def set_source(self, source: WallpaperSource) -> None: ...
    def own_picture(self) -> str | None: ...
    def set_own_picture(self, path: str) -> None: ...
    def own_video(self) -> str | None: ...
    def set_own_video(self, path: str) -> None: ...
    def animation(self) -> Animation: ...
    def set_animation(self, animation: Animation) -> None: ...
    def animation_palette(self, animation: Animation) -> Palette | None: ...
    def set_animation_palette(self, animation: Animation, palette: Palette | None) -> None: ...
    def palette_folder(self, animation: Animation) -> str | None: ...
    def set_palette_folder(self, animation: Animation, folder: str) -> None: ...
    def animation_tuning(self, animation: Animation) -> Tuning: ...
    def set_animation_tuning(self, animation: Animation, tuning: Tuning) -> None: ...


class WallpaperSelection:
    def __init__(self, preference: WallpaperPreference, system: SystemWallpaper,
                 file_exists: Callable[[str], bool],
                 pixels_of: Callable[[str], Sequence[Rgb]]) -> None:
        self._preference = preference
        self._system = system
        self._file_exists = file_exists
        self._pixels_of = pixels_of
        self._listeners: list[Callable[[], None]] = []

    def current(self) -> AnyWallpaper | None:
        worn = self._worn_source()
        if worn is WallpaperSource.OWN:
            return Wallpaper(self._preference.own_picture())
        if worn is WallpaperSource.VIDEO:
            return VideoWallpaper(self._preference.own_video(), self._system.current())
        if worn is WallpaperSource.ANIMATED:
            return self._animated()
        return self._system.current()

    def choices(self) -> list[Choice[WallpaperChoice]]:
        labels: dict[WallpaperChoice, str] = {
            WallpaperSource.SYSTEM: translate("Kasual Desktop", "System wallpaper"),
            WallpaperSource.OWN: self._own_picture_label(),
            WallpaperSource.VIDEO: self._own_video_label(),
            Animation.DRIFTING_LIGHTS: translate("Kasual Desktop", "Animation: drifting lights"),
            Animation.LIGHT_WAVES: translate("Kasual Desktop", "Animation: light waves"),
            Animation.NEBULA: translate("Kasual Desktop", "Animation: nebula")}
        worn = self._worn_choice()
        return [Choice(label, choice, pickable=True, chosen=worn is choice)
                for choice, label in labels.items()]

    def folder_to_pick_from(self) -> str | None:
        return _folder_of(self._preference.own_picture())

    def folder_to_pick_video_from(self) -> str | None:
        return _folder_of(self._preference.own_video())

    def folder_to_pick_colors_from(self, animation: Animation) -> str | None:
        return self._preference.palette_folder(animation)

    def wear_system(self) -> None:
        self._wear(WallpaperSource.SYSTEM)

    def wear_animated(self, animation: Animation) -> None:
        if self._worn_choice() is animation:
            return
        self._preference.set_animation(animation)
        self._preference.set_source(WallpaperSource.ANIMATED)
        self._announce()

    def wear_own(self, path: str) -> None:
        if self._worn_source() is WallpaperSource.OWN and self._preference.own_picture() == path:
            return
        self._preference.set_own_picture(path)
        self._preference.set_source(WallpaperSource.OWN)
        self._announce()

    def wear_own_video(self, path: str) -> None:
        if self._worn_source() is WallpaperSource.VIDEO and self._preference.own_video() == path:
            return
        self._preference.set_own_video(path)
        self._preference.set_source(WallpaperSource.VIDEO)
        self._announce()

    def colors_of(self, animation: Animation) -> Palette:
        return self._preference.animation_palette(animation) or self._system_palette()

    def recolor(self, animation: Animation, place: int, color: Rgb) -> None:
        self._paint(animation, self.colors_of(animation).with_color(place, color))

    def take_colors_from_system(self, animation: Animation) -> None:
        self._paint(animation, None)

    def take_colors_from_picture(self, animation: Animation, path: str) -> None:
        self._preference.set_palette_folder(animation, str(PurePath(path).parent))
        self._paint(animation, palette_of(self._pixels_of(path)))

    def tuning_of(self, animation: Animation) -> Tuning:
        return self._preference.animation_tuning(animation)

    def tune(self, animation: Animation, setting: Setting, level: int) -> None:
        tuning = self.tuning_of(animation).with_level(setting, level)
        if tuning == self.tuning_of(animation):
            return
        self._preference.set_animation_tuning(animation, tuning)
        if self._worn_choice() is animation:
            self._announce()

    def on_change(self, listener: Callable[[], None]) -> None:
        self._listeners.append(listener)

    def _paint(self, animation: Animation, palette: Palette | None) -> None:
        self._preference.set_animation_palette(animation, palette)
        if self._worn_choice() is animation:
            self._announce()

    def _wear(self, source: WallpaperSource) -> None:
        if self._worn_source() is not source:
            self._preference.set_source(source)
            self._announce()

    def _worn_choice(self) -> WallpaperChoice:
        worn = self._worn_source()
        return self._preference.animation() if worn is WallpaperSource.ANIMATED else worn

    def _worn_source(self) -> WallpaperSource:
        source = self._preference.source()
        if source is WallpaperSource.OWN and not self._is_there(self._preference.own_picture()):
            return WallpaperSource.SYSTEM
        if source is WallpaperSource.VIDEO and not self._is_there(self._preference.own_video()):
            return WallpaperSource.SYSTEM
        return source

    def _is_there(self, path: str | None) -> bool:
        return path is not None and self._file_exists(path)

    def _animated(self) -> AnimatedWallpaper:
        animation = self._preference.animation()
        return AnimatedWallpaper(animation, self.colors_of(animation), self._system.current(),
                                 self.tuning_of(animation))

    def _system_palette(self) -> Palette:
        still = self._system.current()
        return palette_of(self._pixels_of(still.image_path) if still is not None else ())

    def _own_picture_label(self) -> str:
        own = self._preference.own_picture()
        if own is None:
            return translate("Kasual Desktop", "Own picture…")
        return translate("Kasual Desktop", "Own picture: {0}").format(PurePath(own).name)

    def _own_video_label(self) -> str:
        own = self._preference.own_video()
        if own is None:
            return translate("Kasual Desktop", "Own video…")
        return translate("Kasual Desktop", "Own video: {0}").format(PurePath(own).name)

    def _announce(self) -> None:
        for listener in self._listeners:
            listener()


def _folder_of(path: str | None) -> str | None:
    return str(PurePath(path).parent) if path is not None else None
