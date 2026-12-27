"""The background sound comes in gently as the desktop returns to the front, gives way briskly, and picks up where it was left."""

from unittest.mock import MagicMock

import pytest
from PyQt6.QtCore import QVariantAnimation
from PyQt6.QtMultimedia import QMediaPlayer

from domain.audio.background_sound import FULL_VOLUME, HeardSound, PlaybackPoint
from infrastructure.common.audio import background_sound_player
from infrastructure.common.audio.background_sound_player import BackgroundSoundPlayer

DROPS = HeardSound("/sounds/Drops.mp3", FULL_VOLUME)
PULSE = HeardSound("/sounds/Pulse.mp3", FULL_VOLUME)
LEFT_MIDWAY = HeardSound("/sounds/Pulse.mp3", FULL_VOLUME, 61_000)


@pytest.fixture
def remembered():
    return []


@pytest.fixture
def player(qapp, monkeypatch, remembered):
    for backend in ("QAudioOutput", "QMediaDevices"):
        monkeypatch.setattr(background_sound_player, backend, MagicMock())
    monkeypatch.setattr(background_sound_player, "QMediaPlayer", MagicMock(MediaStatus=QMediaPlayer.MediaStatus))
    media = _media()
    media.isPlaying.return_value = False
    media.play.side_effect = lambda: setattr(media.isPlaying, 'return_value', True)
    media.stop.side_effect = lambda: setattr(media.isPlaying, 'return_value', False)
    player = BackgroundSoundPlayer(remember=remembered.append)
    player.hear(DROPS)
    yield player
    _fade(player).stop()


def _fade(player):
    return player.findChild(QVariantAnimation)


def _finish_fade(player):
    _fade(player).setCurrentTime(_fade(player).duration())


def _media():
    return background_sound_player.QMediaPlayer.return_value


def _loaded(status=QMediaPlayer.MediaStatus.LoadedMedia):
    _media().mediaStatusChanged.connect.call_args.args[0](status)


def _volume(player):
    return background_sound_player.QAudioOutput.return_value.setVolume.call_args.args[0]


def test_coming_to_the_front_starts_quiet_and_ends_at_the_chosen_volume(player):
    player.play()
    _fade(player).setCurrentTime(_fade(player).duration() // 2)
    assert _volume(player) == pytest.approx(0.25)
    _finish_fade(player)
    assert _volume(player) == pytest.approx(1.0)


def test_comes_in_slower_than_it_gives_way(player):
    player.play()
    coming_in = _fade(player).duration()
    _finish_fade(player)
    player.pause()
    assert _fade(player).duration() < coming_in


def test_playing_again_while_coming_in_does_not_restart_the_fade(player):
    player.play()
    _fade(player).setCurrentTime(1000)
    player.play()
    assert _fade(player).currentTime() >= 1000


def test_another_sound_picked_in_front_comes_in_briskly(player):
    player.play()
    coming_in = _fade(player).duration()
    _finish_fade(player)
    player.hear(PULSE)
    _finish_fade(player)
    assert _fade(player).endValue() == 1.0
    assert _fade(player).duration() < coming_in


def test_a_sound_left_midway_resumes_there_once_loaded(player):
    player.hear(LEFT_MIDWAY)
    _finish_fade(player)
    _loaded()
    _media().setPosition.assert_called_once_with(61_000)


def test_does_not_seek_before_the_sound_is_loaded(player):
    player.hear(LEFT_MIDWAY)
    _finish_fade(player)
    _loaded(QMediaPlayer.MediaStatus.LoadingMedia)
    _media().setPosition.assert_not_called()


def test_resumes_only_once(player):
    player.hear(LEFT_MIDWAY)
    _finish_fade(player)
    _loaded()
    _loaded(QMediaPlayer.MediaStatus.BufferedMedia)
    _media().setPosition.assert_called_once()


def test_remembers_where_the_sound_plays(player, remembered):
    _media().position.return_value = 42_000
    player.remember_where_it_plays()
    assert remembered[-1] == PlaybackPoint(DROPS.path, 42_000)


def test_remembers_the_resume_point_while_the_sound_still_loads(player, remembered):
    _media().position.return_value = 0
    player.hear(LEFT_MIDWAY)
    _finish_fade(player)
    player.remember_where_it_plays()
    assert remembered[-1] == PlaybackPoint(LEFT_MIDWAY.path, 61_000)


def test_remembers_where_it_stopped_once_it_gives_way(player, remembered):
    player.play()
    _finish_fade(player)
    remembered.clear()
    _media().position.return_value = 42_000
    player.pause()
    _finish_fade(player)
    assert remembered == [PlaybackPoint(DROPS.path, 42_000)]


def test_remembers_nothing_in_silence(player, remembered):
    player.hear(HeardSound(None, FULL_VOLUME))
    _finish_fade(player)
    remembered.clear()
    player.remember_where_it_plays()
    assert remembered == []


def test_lets_the_audio_output_go_once_quiet_and_keeps_its_place(player):
    media = _media()
    media.position.return_value = 42_000
    media.stop.side_effect = lambda: setattr(media.position, 'return_value', 0)
    media.setPosition.side_effect = lambda position: setattr(media.position, 'return_value', position)
    player.play()
    _finish_fade(player)
    media.stop.reset_mock()
    player.pause()
    media.stop.assert_not_called()
    _finish_fade(player)
    media.stop.assert_called_once()
    assert media.position() == 42_000
