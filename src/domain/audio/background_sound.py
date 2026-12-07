"""The sound Kasual Desktop plays behind itself: none, one from its library or a file the user picked, at the volume the user set, heard at once."""

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import PurePath
from typing import Protocol

from domain.shared.choice import Choice
from domain.shared.i18n import translate

DEFAULT_VOLUME = 30
VOLUME_STEP = 5
SILENT = 0
FULL_VOLUME = 100


class SoundSource(StrEnum):
    NONE = "none"
    LIBRARY = "library"
    OWN = "own"


@dataclass(frozen=True)
class LibrarySound:
    file: str
    title: Callable[[], str] = field(compare=False)


THE_LONG_PAUSE = LibrarySound(
    "The_Long_Pause.mp3", lambda: translate("BackgroundSound", "The Long Pause"))
LIBRARY = (
    LibrarySound("Drops.mp3", lambda: translate("BackgroundSound", "Drops")),
    LibrarySound("Moonlight.mp3", lambda: translate("BackgroundSound", "Moonlight")),
    LibrarySound("Pulse.mp3", lambda: translate("BackgroundSound", "Pulse")),
    THE_LONG_PAUSE,
)
DEFAULT_SOURCE = SoundSource.LIBRARY
DEFAULT_LIBRARY_SOUND = THE_LONG_PAUSE

BackgroundSoundChoice = SoundSource | LibrarySound


@dataclass(frozen=True)
class HeardSound:
    path: str | None
    volume: int


class BackgroundSoundPreference(Protocol):
    def source(self) -> SoundSource: ...
    def set_source(self, source: SoundSource) -> None: ...
    def library_sound(self) -> str | None: ...
    def set_library_sound(self, file: str) -> None: ...
    def own_sound(self) -> str | None: ...
    def set_own_sound(self, path: str) -> None: ...
    def volume(self) -> int: ...
    def set_volume(self, volume: int) -> None: ...


class BackgroundSoundSelection:
    def __init__(self, preference: BackgroundSoundPreference,
                 path_in_library: Callable[[str], str],
                 sound_exists: Callable[[str], bool]) -> None:
        self._preference = preference
        self._path_in_library = path_in_library
        self._sound_exists = sound_exists
        self._auditioned: str | None = None
        self._listeners: list[Callable[[], None]] = []

    def heard(self) -> HeardSound:
        return HeardSound(self._auditioned or self._worn_path(), self.volume())

    def choices(self) -> list[Choice[BackgroundSoundChoice]]:
        worn = self._worn_choice()
        silence = Choice(translate("Kasual Desktop", "No background sound"), SoundSource.NONE,
                         pickable=True, chosen=worn is SoundSource.NONE)
        library = [Choice(sound.title(), sound, pickable=True, chosen=worn == sound)
                   for sound in LIBRARY]
        own = Choice(self._own_label(), SoundSource.OWN, pickable=True, chosen=worn is SoundSource.OWN)
        return [silence, *library, own]

    def folder_to_pick_from(self) -> str | None:
        own = self._preference.own_sound()
        return str(PurePath(own).parent) if own is not None else None

    def play_nothing(self) -> None:
        if self._worn_choice() is not SoundSource.NONE:
            self._preference.set_source(SoundSource.NONE)
            self._announce()

    def play_from_library(self, sound: LibrarySound) -> None:
        if self._worn_choice() == sound:
            return
        self._preference.set_library_sound(sound.file)
        self._preference.set_source(SoundSource.LIBRARY)
        self._announce()

    def play_own(self, path: str) -> None:
        already_heard = self.heard().path
        self._auditioned = None
        self._preference.set_own_sound(path)
        self._preference.set_source(SoundSource.OWN)
        if already_heard != path:
            self._announce()

    def audition(self, path: str | None) -> None:
        if path != self._auditioned:
            self._auditioned = path
            self._announce()

    def end_audition(self) -> None:
        self.audition(None)

    def volume(self) -> int:
        return self._preference.volume()

    def set_volume(self, volume: int) -> bool:
        volume = max(SILENT, min(FULL_VOLUME, volume))
        if volume == self.volume():
            return False
        self._preference.set_volume(volume)
        self._announce()
        return True

    def on_change(self, listener: Callable[[], None]) -> None:
        self._listeners.append(listener)

    def _worn_choice(self) -> BackgroundSoundChoice:
        source = self._preference.source()
        if source is SoundSource.OWN and self._own_sound_exists():
            return SoundSource.OWN
        if source is SoundSource.LIBRARY and (sound := self._library_sound()) is not None:
            return sound
        return SoundSource.NONE

    def _worn_path(self) -> str | None:
        worn = self._worn_choice()
        if isinstance(worn, LibrarySound):
            return self._path_in_library(worn.file)
        if worn is SoundSource.OWN:
            return self._preference.own_sound()
        return None

    def _library_sound(self) -> LibrarySound | None:
        file = self._preference.library_sound()
        return next((sound for sound in LIBRARY if sound.file == file
                     and self._sound_exists(self._path_in_library(file))), None)

    def _own_sound_exists(self) -> bool:
        own = self._preference.own_sound()
        return own is not None and self._sound_exists(own)

    def _own_label(self) -> str:
        own = self._preference.own_sound()
        if own is None:
            return translate("Kasual Desktop", "Own sound…")
        return translate("Kasual Desktop", "Own sound: {0}").format(PurePath(own).name)

    def _announce(self) -> None:
        for listener in self._listeners:
            listener()


def volume_label(volume: int) -> str:
    return f"{volume}%"

