"""The sound Kasual Desktop plays behind itself: none, one from its library or a file the user picked, at the volume the user set, heard at once."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePath
from typing import Protocol

from domain.shared.choice import Choice
from domain.shared.i18n import translate

DEFAULT_VOLUME = 50
VOLUME_STEP = 5
SILENT = 0
FULL_VOLUME = 100


class SoundSource(StrEnum):
    NONE = "none"
    LIBRARY = "library"
    OWN = "own"


@dataclass(frozen=True)
class License:
    name: str
    url: str


@dataclass(frozen=True)
class LibrarySound:
    file: str
    title: str
    author: str
    license: License
    source_url: str

    @property
    def label(self) -> str:
        return f"{self.title} – {self.author}"


_CC_BY = License("Creative Commons: By Attribution 4.0 (CC BY 4.0)",
                 "https://creativecommons.org/licenses/by/4.0/")
_CC0 = License("CC0 1.0 Universal (public domain)",
               "https://creativecommons.org/publicdomain/zero/1.0/")
_INCOMPETECH = "https://incompetech.com/music/royalty-free/music.html"
_GEMINI_MUSIC = "https://gemini.google/overview/music-generation/"

THE_LONG_PAUSE = LibrarySound(
    "The_Long_Pause.ogg", "The Long Pause", "Google Lyria 3.5 (AI)", _CC0, _GEMINI_MUSIC)
LIBRARY = (
    LibrarySound("Galactic_Rap.ogg", "Galactic Rap", "Kevin MacLeod", _CC_BY, _INCOMPETECH),
    LibrarySound("Synthwave_15k.ogg", "Synthwave 15k", "The Cynic Project", _CC0,
                 "https://opengameart.org/content/calm-ambient-2-synthwave-15k"),
    THE_LONG_PAUSE,
    LibrarySound("Low_Light_Protocol.ogg", "Low Light Protocol", "Google Lyria 3.5 (AI)", _CC0,
                 _GEMINI_MUSIC),
)
DEFAULT_SOURCE = SoundSource.LIBRARY
DEFAULT_LIBRARY_SOUND = THE_LONG_PAUSE

BackgroundSoundChoice = SoundSource | LibrarySound


@dataclass(frozen=True)
class HeardSound:
    path: str | None
    volume: int
    resume_at_ms: int = 0


@dataclass(frozen=True)
class PlaybackPoint:
    path: str
    position_ms: int


class BackgroundSoundPreference(Protocol):
    def source(self) -> SoundSource: ...
    def set_source(self, source: SoundSource) -> None: ...
    def library_sound(self) -> str | None: ...
    def set_library_sound(self, file: str) -> None: ...
    def own_sound(self) -> str | None: ...
    def set_own_sound(self, path: str) -> None: ...
    def volume(self) -> int: ...
    def set_volume(self, volume: int) -> None: ...
    def playback_point(self) -> PlaybackPoint | None: ...
    def set_playback_point(self, point: PlaybackPoint) -> None: ...


class BackgroundSoundSelection:
    def __init__(self, preference: BackgroundSoundPreference,
                 path_in_library: Callable[[str], str],
                 sound_exists: Callable[[str], bool],
                 library: Sequence[LibrarySound] = LIBRARY) -> None:
        self._preference = preference
        self._path_in_library = path_in_library
        self._sound_exists = sound_exists
        self._library = library
        self._auditioned: str | None = None
        self._listeners: list[Callable[[], None]] = []

    def heard(self) -> HeardSound:
        path = self._auditioned or self._worn_path()
        return HeardSound(path, self.volume(), self._resume_point_in(path))

    def remember_playback(self, point: PlaybackPoint) -> None:
        if point != self._preference.playback_point():
            self._preference.set_playback_point(point)

    def choices(self) -> list[Choice[BackgroundSoundChoice]]:
        worn = self._worn_choice()
        silence = Choice(translate("Kasual Desktop", "No background sound"), SoundSource.NONE,
                         pickable=True, chosen=worn is SoundSource.NONE)
        library = [Choice(sound.label, sound, pickable=True, chosen=worn == sound)
                   for sound in self._library]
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

    def _resume_point_in(self, path: str | None) -> int:
        point = self._preference.playback_point()
        return point.position_ms if point is not None and point.path == path else 0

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
        return next((sound for sound in self._library if sound.file == file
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

