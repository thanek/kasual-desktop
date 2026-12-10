"""The background sound comes in gently as the desktop returns to the front, and gives way briskly."""

from unittest.mock import MagicMock

import pytest
from PyQt6.QtCore import QVariantAnimation

from domain.audio.background_sound import FULL_VOLUME, HeardSound
from infrastructure.common.audio import background_sound_player
from infrastructure.common.audio.background_sound_player import BackgroundSoundPlayer

DROPS = HeardSound("/sounds/Drops.mp3", FULL_VOLUME)
PULSE = HeardSound("/sounds/Pulse.mp3", FULL_VOLUME)


@pytest.fixture
def player(qapp, monkeypatch):
    for backend in ("QAudioOutput", "QMediaDevices", "QMediaPlayer"):
        monkeypatch.setattr(background_sound_player, backend, MagicMock())
    player = BackgroundSoundPlayer()
    player.hear(DROPS)
    yield player
    _fade(player).stop()


def _fade(player):
    return player.findChild(QVariantAnimation)


def _finish_fade(player):
    _fade(player).setCurrentTime(_fade(player).duration())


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
