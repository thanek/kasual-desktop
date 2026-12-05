"""The wallpaper Kasual Desktop shows: the system's own or a picture the user picked, worn at once."""

from collections.abc import Callable
from enum import StrEnum
from pathlib import PurePath
from typing import Protocol

from domain.shared.choice import Choice
from domain.shared.i18n import translate
from domain.shell.wallpaper import SystemWallpaper, Wallpaper


class WallpaperSource(StrEnum):
    SYSTEM = "system"
    OWN = "own"


class WallpaperPreference(Protocol):
    def source(self) -> WallpaperSource: ...
    def set_source(self, source: WallpaperSource) -> None: ...
    def own_picture(self) -> str | None: ...
    def set_own_picture(self, path: str) -> None: ...


class WallpaperSelection:
    def __init__(self, preference: WallpaperPreference, system: SystemWallpaper,
                 picture_exists: Callable[[str], bool]) -> None:
        self._preference = preference
        self._system = system
        self._picture_exists = picture_exists
        self._listeners: list[Callable[[], None]] = []

    def current(self) -> Wallpaper | None:
        if self._worn_source() is WallpaperSource.OWN:
            return Wallpaper(self._preference.own_picture())
        return self._system.current()

    def choices(self) -> list[Choice[WallpaperSource]]:
        worn = self._worn_source()
        return [
            Choice(translate("Kasual Desktop", "System wallpaper"), WallpaperSource.SYSTEM,
                   pickable=True, chosen=worn is WallpaperSource.SYSTEM),
            Choice(self._own_label(), WallpaperSource.OWN,
                   pickable=True, chosen=worn is WallpaperSource.OWN),
        ]

    def folder_to_pick_from(self) -> str | None:
        own = self._preference.own_picture()
        return str(PurePath(own).parent) if own is not None else None

    def wear_system(self) -> None:
        if self._worn_source() is not WallpaperSource.SYSTEM:
            self._preference.set_source(WallpaperSource.SYSTEM)
            self._announce()

    def wear_own(self, path: str) -> None:
        if self._worn_source() is WallpaperSource.OWN and self._preference.own_picture() == path:
            return
        self._preference.set_own_picture(path)
        self._preference.set_source(WallpaperSource.OWN)
        self._announce()

    def on_change(self, listener: Callable[[], None]) -> None:
        self._listeners.append(listener)

    def _worn_source(self) -> WallpaperSource:
        own = self._preference.own_picture()
        if own is None or not self._picture_exists(own):
            return WallpaperSource.SYSTEM
        return self._preference.source()

    def _own_label(self) -> str:
        own = self._preference.own_picture()
        if own is None:
            return translate("Kasual Desktop", "Own picture…")
        return translate("Kasual Desktop", "Own picture: {0}").format(PurePath(own).name)

    def _announce(self) -> None:
        for listener in self._listeners:
            listener()
