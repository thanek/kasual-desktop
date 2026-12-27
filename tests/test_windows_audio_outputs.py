"""Tests for listing and switching the playback devices of Windows."""

import sys
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows Core Audio")

if sys.platform == "win32":
    from pycaw.constants import ERole

    from domain.audio.output import AudioOutput
    from infrastructure.windows.audio import endpoints, outputs
    from infrastructure.windows.audio.outputs import WindowsAudioOutputs


class Devices:
    def __init__(self):
        self.playing = {"speakers": "Speakers (Realtek)", "tv": "TV (NVIDIA)"}
        self.default = "speakers"

    def playing_devices(self):
        return self.playing

    def default_device_id(self):
        return self.default

    def make_default(self, device_id):
        self.default = device_id


def _failing(*_args):
    raise OSError("no audio service")


@pytest.fixture
def devices(monkeypatch):
    fake = Devices()
    monkeypatch.setattr(outputs, "endpoints", fake)
    return fake


def test_offers_every_device_that_can_play(devices):
    assert WindowsAudioOutputs().available() == [
        AudioOutput("speakers", "Speakers (Realtek)"), AudioOutput("tv", "TV (NVIDIA)")]


def test_activating_an_output_makes_it_the_default(devices):
    audio = WindowsAudioOutputs()
    audio.activate("tv")
    assert audio.active() == "tv"


def test_without_an_audio_service_nothing_is_offered(monkeypatch):
    monkeypatch.setattr(outputs, "endpoints", SimpleNamespace(
        playing_devices=_failing, default_device_id=_failing, make_default=_failing))
    audio = WindowsAudioOutputs()
    audio.activate("tv")
    assert (audio.available(), audio.active()) == ([], None)


def test_calls_stay_on_the_device_the_user_chose_for_them(monkeypatch):
    switched = []
    monkeypatch.setattr(endpoints.AudioUtilities, "SetDefaultDevice",
                        lambda device_id, roles: switched.append((device_id, roles)))
    endpoints.make_default("tv")
    assert switched == [("tv", [ERole.eConsole, ERole.eMultimedia])]
