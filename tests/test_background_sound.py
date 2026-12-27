"""The background sound the user picks: none, from the library or their own, at their volume."""

from pathlib import Path, PurePath

import pytest

from domain.audio import background_sound
from domain.audio.background_sound import (
    DEFAULT_VOLUME, BackgroundSoundSelection, HeardSound, LibrarySound, License, PlaybackPoint,
    SoundSource,
)

FREE = License("Free License", "https://example.org/free")
DROPS = LibrarySound("Drops.mp3", "Drops", "Rain Maker", FREE, "https://example.org/drops")
PULSE = LibrarySound("Pulse.mp3", "Pulse", "Rain Maker", FREE, "https://example.org/pulse")
LIBRARY = (DROPS, PULSE)
LIBRARY_FOLDER = "/usr/share/kasual-desktop/assets/sounds/bg"
BUNDLED_FOLDER = Path(__file__).parent.parent / "assets" / "sounds"


class FakePreference:
    def __init__(self):
        self._source = SoundSource.NONE
        self._library_sound = None
        self._own_sound = None
        self._volume = DEFAULT_VOLUME
        self._playback_point = None
        self.playback_points_stored = 0

    def source(self):
        return self._source

    def set_source(self, source):
        self._source = source

    def library_sound(self):
        return self._library_sound

    def set_library_sound(self, file):
        self._library_sound = file

    def own_sound(self):
        return self._own_sound

    def set_own_sound(self, path):
        self._own_sound = path

    def volume(self):
        return self._volume

    def set_volume(self, volume):
        self._volume = volume

    def playback_point(self):
        return self._playback_point

    def set_playback_point(self, point):
        self._playback_point = point
        self.playback_points_stored += 1


def _in_library(file):
    return f"{LIBRARY_FOLDER}/{file}"


@pytest.fixture
def existing():
    return {_in_library(sound.file) for sound in LIBRARY} | {"/home/user/rain.ogg"}


@pytest.fixture
def preference():
    return FakePreference()


@pytest.fixture
def selection(preference, existing):
    selection = BackgroundSoundSelection(preference, _in_library, existing.__contains__, LIBRARY)
    selection.changes = []
    selection.on_change(lambda: selection.changes.append(selection.heard()))
    return selection


def _chosen(selection):
    return [choice.value for choice in selection.choices() if choice.chosen]


class TestBundledLibrary:
    def test_lists_exactly_the_bundled_files(self):
        bundled = {file.name for file in (BUNDLED_FOLDER / "bg").iterdir()}
        assert {sound.file for sound in background_sound.LIBRARY} == bundled

    @pytest.mark.parametrize("sound", background_sound.LIBRARY, ids=lambda sound: sound.title)
    def test_credits_every_sound_in_the_readme(self, sound):
        credits = (BUNDLED_FOLDER / "README.md").read_text(encoding="utf-8")
        assert sound.title in credits
        assert sound.author in credits
        assert sound.license.url in credits
        assert sound.source_url in credits


class TestChoices:
    def test_offers_silence_then_the_library_then_an_own_sound(self, selection):
        values = [choice.value for choice in selection.choices()]
        assert values == [SoundSource.NONE, *LIBRARY, SoundSource.OWN]

    def test_is_silent_at_the_default_volume_without_a_choice(self, selection):
        assert _chosen(selection) == [SoundSource.NONE]
        assert selection.heard() == HeardSound(None, DEFAULT_VOLUME)

    def test_names_each_library_sound_and_credits_its_author(self, selection):
        labels = [choice.label for choice in selection.choices()]
        assert "Drops – Rain Maker" in labels

    def test_names_the_own_sound_once_picked(self, selection):
        assert selection.choices()[-1].label == "Own sound…"
        selection.play_own("/home/user/rain.ogg")
        assert selection.choices()[-1].label == "Own sound: rain.ogg"


class TestPlaying:
    def test_plays_a_library_sound_from_the_library(self, selection):
        selection.play_from_library(DROPS)
        assert _chosen(selection) == [DROPS]
        assert selection.changes == [HeardSound(_in_library(DROPS.file), DEFAULT_VOLUME)]

    def test_plays_an_own_sound(self, selection):
        selection.play_own("/home/user/rain.ogg")
        assert _chosen(selection) == [SoundSource.OWN]
        assert selection.heard().path == "/home/user/rain.ogg"
        assert selection.folder_to_pick_from() == str(PurePath("/home/user"))

    def test_plays_nothing_again(self, selection):
        selection.play_from_library(DROPS)
        selection.play_nothing()
        assert selection.heard().path is None

    def test_the_same_choice_again_changes_nothing(self, selection):
        selection.play_from_library(DROPS)
        selection.play_from_library(DROPS)
        selection.play_nothing()
        selection.play_nothing()
        assert len(selection.changes) == 2

    def test_a_vanished_own_sound_is_silence(self, selection, existing):
        selection.play_own("/home/user/rain.ogg")
        existing.discard("/home/user/rain.ogg")
        assert _chosen(selection) == [SoundSource.NONE]
        assert selection.heard().path is None

    def test_a_library_sound_missing_from_the_disk_is_silence(self, selection, existing):
        selection.play_from_library(DROPS)
        existing.discard(_in_library(DROPS.file))
        assert selection.heard().path is None

    def test_a_library_sound_no_longer_in_the_library_is_silence(self, selection, preference):
        preference.set_library_sound("gone.mp3")
        preference.set_source(SoundSource.LIBRARY)
        assert _chosen(selection) == [SoundSource.NONE]


class TestAudition:
    def test_is_heard_instead_of_the_chosen_sound(self, selection):
        selection.play_from_library(DROPS)
        selection.audition("/home/user/rain.ogg")
        assert selection.heard().path == "/home/user/rain.ogg"
        assert _chosen(selection) == [DROPS]

    def test_ending_it_brings_the_chosen_sound_back(self, selection):
        selection.play_from_library(DROPS)
        selection.audition("/home/user/rain.ogg")
        selection.end_audition()
        assert selection.heard().path == _in_library(DROPS.file)

    def test_picking_the_auditioned_sound_keeps_it_playing_without_a_change(self, selection):
        selection.audition("/home/user/rain.ogg")
        selection.play_own("/home/user/rain.ogg")
        selection.end_audition()
        assert selection.changes == [HeardSound("/home/user/rain.ogg", DEFAULT_VOLUME)]
        assert _chosen(selection) == [SoundSource.OWN]


class TestVolume:
    def test_is_set_and_heard(self, selection):
        assert selection.set_volume(65)
        assert selection.heard().volume == 65
        assert selection.changes == [HeardSound(None, 65)]

    @pytest.mark.parametrize("asked, set_to", [(-10, 0), (120, 100)])
    def test_stays_between_silence_and_full(self, selection, asked, set_to):
        selection.set_volume(asked)
        assert selection.volume() == set_to

    def test_the_same_volume_again_changes_nothing(self, selection):
        assert not selection.set_volume(DEFAULT_VOLUME)
        assert selection.changes == []


class TestPlaybackPoint:
    def test_the_sound_heard_resumes_where_it_was_left(self, selection):
        selection.play_from_library(DROPS)
        selection.remember_playback(PlaybackPoint(_in_library(DROPS.file), 61_000))
        assert selection.heard().resume_at_ms == 61_000

    def test_another_sound_starts_from_the_beginning(self, selection):
        selection.play_from_library(DROPS)
        selection.remember_playback(PlaybackPoint(_in_library(DROPS.file), 61_000))
        selection.play_from_library(PULSE)
        assert selection.heard().resume_at_ms == 0

    def test_silence_has_nothing_to_resume(self, selection):
        assert selection.heard() == HeardSound(None, DEFAULT_VOLUME, 0)

    def test_the_same_point_again_is_not_stored_twice(self, selection, preference):
        point = PlaybackPoint(_in_library(DROPS.file), 61_000)
        selection.remember_playback(point)
        selection.remember_playback(point)
        assert preference.playback_points_stored == 1
