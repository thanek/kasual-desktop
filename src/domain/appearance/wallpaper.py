"""The wallpaper Kasual Desktop shows: the system's own, a picture the user picked or one of its animations in the system wallpaper's colours, worn at once."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePath
from typing import Protocol

from domain.appearance.palette import Palette, Rgb, palette_of
from domain.shared.choice import Choice
from domain.shared.i18n import translate
from domain.shell.wallpaper import SystemWallpaper, Wallpaper


class WallpaperSource(StrEnum):
    SYSTEM = "system"
    OWN = "own"
    ANIMATED = "animated"


class Animation(StrEnum):
    DRIFTING_LIGHTS = "drifting_lights"
    LIGHT_WAVES = "light_waves"


WallpaperChoice = WallpaperSource | Animation


@dataclass(frozen=True)
class AnimatedWallpaper:
    animation: Animation
    palette: Palette
    still: Wallpaper | None


class WornWallpaper(Protocol):
    def current(self) -> Wallpaper | AnimatedWallpaper | None: ...


class WallpaperPreference(Protocol):
    def source(self) -> WallpaperSource: ...
    def set_source(self, source: WallpaperSource) -> None: ...
    def own_picture(self) -> str | None: ...
    def set_own_picture(self, path: str) -> None: ...
    def animation(self) -> Animation: ...
    def set_animation(self, animation: Animation) -> None: ...


class WallpaperSelection:
    def __init__(self, preference: WallpaperPreference, system: SystemWallpaper,
                 picture_exists: Callable[[str], bool],
                 pixels_of: Callable[[str], Sequence[Rgb]]) -> None:
        self._preference = preference
        self._system = system
        self._picture_exists = picture_exists
        self._pixels_of = pixels_of
        self._listeners: list[Callable[[], None]] = []

    def current(self) -> Wallpaper | AnimatedWallpaper | None:
        worn = self._worn_source()
        if worn is WallpaperSource.OWN:
            return Wallpaper(self._preference.own_picture())
        if worn is WallpaperSource.ANIMATED:
            return self._animated()
        return self._system.current()

    def choices(self) -> list[Choice[WallpaperChoice]]:
        labels: dict[WallpaperChoice, str] = {
            WallpaperSource.SYSTEM: translate("Kasual Desktop", "System wallpaper"),
            WallpaperSource.OWN: self._own_label(),
            Animation.DRIFTING_LIGHTS: translate("Kasual Desktop", "Animation: drifting lights"),
            Animation.LIGHT_WAVES: translate("Kasual Desktop", "Animation: light waves")}
        worn = self._worn_choice()
        return [Choice(label, choice, pickable=True, chosen=worn is choice)
                for choice, label in labels.items()]

    def folder_to_pick_from(self) -> str | None:
        own = self._preference.own_picture()
        return str(PurePath(own).parent) if own is not None else None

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

    def on_change(self, listener: Callable[[], None]) -> None:
        self._listeners.append(listener)

    def _wear(self, source: WallpaperSource) -> None:
        if self._worn_source() is not source:
            self._preference.set_source(source)
            self._announce()

    def _worn_choice(self) -> WallpaperChoice:
        worn = self._worn_source()
        return self._preference.animation() if worn is WallpaperSource.ANIMATED else worn

    def _worn_source(self) -> WallpaperSource:
        source = self._preference.source()
        if source is WallpaperSource.OWN and not self._own_picture_exists():
            return WallpaperSource.SYSTEM
        return source

    def _own_picture_exists(self) -> bool:
        own = self._preference.own_picture()
        return own is not None and self._picture_exists(own)

    def _animated(self) -> AnimatedWallpaper:
        still = self._system.current()
        pixels = self._pixels_of(still.image_path) if still is not None else ()
        return AnimatedWallpaper(self._preference.animation(), palette_of(pixels), still)

    def _own_label(self) -> str:
        own = self._preference.own_picture()
        if own is None:
            return translate("Kasual Desktop", "Own picture…")
        return translate("Kasual Desktop", "Own picture: {0}").format(PurePath(own).name)

    def _announce(self) -> None:
        for listener in self._listeners:
            listener()
