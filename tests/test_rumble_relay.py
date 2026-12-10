"""How vibrations asked of the virtual pad reach the physical one."""

import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="force feedback goes through evdev")

from evdev import ecodes as e

from infrastructure.linux.input.rumble_relay import RumbleRelay


class _AskingUInput:
    def __init__(self):
        self.requests = []
        self.answered = []

    def read(self):
        pending, self.requests = self.requests, []
        return iter(pending)

    def begin_upload(self, request_id):
        return SimpleNamespace(effect=SimpleNamespace(id=request_id), retval=None)

    def begin_erase(self, request_id):
        return SimpleNamespace(effect_id=request_id, retval=None)

    def end_upload(self, upload):
        self.answered.append(upload)

    end_erase = end_upload


def _upload(effect):
    return SimpleNamespace(type=e.EV_UINPUT, code=e.UI_FF_UPLOAD, value=effect)


def _erase(effect):
    return SimpleNamespace(type=e.EV_UINPUT, code=e.UI_FF_ERASE, value=effect)


def _play(code, value=1):
    return SimpleNamespace(type=e.EV_FF, code=code, value=value)


@pytest.fixture
def uinput():
    return _AskingUInput()


@pytest.fixture
def motors():
    motors = MagicMock(uploaded_ids=[])

    def upload(effect):
        motors.uploaded_ids.append(effect.id)
        return 7

    motors.upload_effect.side_effect = upload
    return motors


@pytest.fixture
def ask(uinput, motors):
    relay = RumbleRelay(uinput, motors)

    def ask(*requests):
        uinput.requests = list(requests)
        relay.relay_pending()

    return ask


def test_effect_plays_under_the_id_the_physical_pad_gave_it(ask, motors):
    ask(_upload(0), _play(0))
    motors.write.assert_called_once_with(e.EV_FF, 7, 1)


def test_app_keeps_the_id_it_knows(ask, uinput):
    ask(_upload(0))
    assert (uinput.answered[0].effect.id, uinput.answered[0].retval) == (0, 0)


def test_changed_effect_replaces_the_one_already_on_the_pad(ask, motors):
    ask(_upload(0), _upload(0))
    assert motors.uploaded_ids == [-1, 7]


def test_erased_effect_no_longer_plays(ask, motors):
    ask(_upload(0), _erase(0), _play(0))
    motors.erase_effect.assert_called_once_with(7)
    motors.write.assert_not_called()


def test_strength_applies_to_the_whole_pad(ask, motors):
    ask(_play(e.FF_GAIN, 0x8000))
    motors.write.assert_called_once_with(e.EV_FF, e.FF_GAIN, 0x8000)


def test_app_is_told_when_the_pad_refuses_the_effect(ask, uinput, motors):
    motors.upload_effect.side_effect = OSError(28, "No space left on device")
    ask(_upload(0))
    assert uinput.answered[0].retval == -28


def test_unplugged_pad_does_not_break_the_relay(ask, motors):
    motors.write.side_effect = OSError(19, "No such device")
    ask(_upload(0), _play(0))
