"""How vibrations asked of the virtual pad reach the physical one."""

import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="force feedback goes through evdev")

from evdev import UInputError, ecodes as e

from infrastructure.linux.input.rumble_relay import RumbleRelay


class _AskingUInput:
    def __init__(self):
        self.requests = []
        self.answered = []
        self.probed = False
        self.unannounced = {}
        self.no_longer_waiting = set()

    def read(self):
        pending, self.requests = self.requests, []
        return iter(pending)

    def begin_upload(self, request_id):
        self._refuse_unless_waiting("upload", request_id)
        return SimpleNamespace(effect=SimpleNamespace(id=request_id), retval=None)

    def begin_erase(self, request_id):
        self._refuse_unless_waiting("erase", request_id)
        return SimpleNamespace(effect_id=request_id, retval=None)

    def end_upload(self, upload):
        self.answered.append(upload)

    end_erase = end_upload

    def lose_the_announcement_of(self, kind):
        self.unannounced[kind] = True

    def _refuse_unless_waiting(self, kind, request_id):
        if self.probed and not self.unannounced.pop(kind, False):
            raise UInputError("nothing waits")
        if request_id in self.no_longer_waiting:
            raise UInputError("no longer waits")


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


class TestPadThatComesBack:
    @pytest.fixture
    def relay(self, uinput, motors):
        return RumbleRelay(uinput, motors)

    @pytest.fixture
    def returned(self):
        returned = MagicMock()
        returned.upload_effect.return_value = 3
        return returned

    @staticmethod
    def _ask(relay, uinput, *requests):
        uinput.requests = list(requests)
        relay.relay_pending()

    def test_app_gets_its_answers_while_the_pad_is_away(self, relay, uinput, motors):
        relay.unplug()
        self._ask(relay, uinput, _upload(0), _play(0), _play(e.FF_GAIN, 9), _erase(0))
        assert [answer.retval for answer in uinput.answered] == [0, 0]
        assert motors.method_calls == []

    def test_effect_uploaded_earlier_plays_on_the_returned_pad(self, relay, uinput, returned):
        self._ask(relay, uinput, _upload(0))
        relay.unplug()
        relay.plug_into(returned)
        self._ask(relay, uinput, _play(0))
        returned.write.assert_called_once_with(e.EV_FF, 3, 1)

    def test_effect_uploaded_meanwhile_plays_too(self, relay, uinput, returned):
        relay.unplug()
        self._ask(relay, uinput, _upload(0))
        relay.plug_into(returned)
        self._ask(relay, uinput, _play(0))
        returned.write.assert_called_once_with(e.EV_FF, 3, 1)

    def test_effect_erased_meanwhile_is_not_restored(self, relay, uinput, returned):
        self._ask(relay, uinput, _upload(0))
        relay.unplug()
        self._ask(relay, uinput, _erase(0))
        relay.plug_into(returned)
        returned.upload_effect.assert_not_called()

    def test_strength_is_restored(self, relay, uinput, returned):
        self._ask(relay, uinput, _play(e.FF_GAIN, 0x8000))
        relay.unplug()
        relay.plug_into(returned)
        returned.write.assert_called_once_with(e.EV_FF, e.FF_GAIN, 0x8000)

    def test_upload_to_a_pad_just_gone_is_kept_for_its_return(self, relay, uinput, motors, returned):
        motors.upload_effect.side_effect = OSError(19, "No such device")
        self._ask(relay, uinput, _upload(0))
        assert uinput.answered[0].retval == 0
        relay.unplug()
        relay.plug_into(returned)
        returned.upload_effect.assert_called_once()


class TestUnannouncedRequests:
    @pytest.fixture
    def now(self):
        return SimpleNamespace(seconds=100.0)

    @pytest.fixture
    def relay(self, uinput, motors, now):
        uinput.probed = True
        return RumbleRelay(uinput, motors, clock=lambda: now.seconds)

    def test_lost_upload_is_answered(self, relay, uinput, motors):
        uinput.lose_the_announcement_of("upload")
        relay.answer_unannounced()
        assert [answer.retval for answer in uinput.answered] == [0]
        motors.upload_effect.assert_called_once()

    def test_lost_erase_stops_the_effect(self, relay, uinput, motors, now):
        uinput.lose_the_announcement_of("upload")
        relay.answer_unannounced()
        now.seconds += 1
        uinput.lose_the_announcement_of("erase")
        relay.answer_unannounced()
        motors.erase_effect.assert_called_once_with(7)

    def test_nothing_is_answered_when_nothing_waits(self, relay, uinput):
        relay.answer_unannounced()
        assert uinput.answered == []

    def test_checks_are_spaced_out(self, relay, uinput, now):
        relay.answer_unannounced()
        uinput.lose_the_announcement_of("upload")
        relay.answer_unannounced()
        assert uinput.answered == []
        now.seconds += 1
        relay.answer_unannounced()
        assert len(uinput.answered) == 1


def test_late_announcement_does_not_hold_up_the_next_request(ask, uinput):
    uinput.no_longer_waiting = {3}
    ask(_upload(3), _upload(0))
    assert [answer.effect.id for answer in uinput.answered] == [0]


def test_failed_play_does_not_leave_the_next_request_unanswered(ask, uinput, motors):
    ask(_upload(0))
    motors.write.side_effect = OSError(5, "Input/output error")
    ask(_play(0), _upload(1))
    assert [answer.effect.id for answer in uinput.answered] == [0, 1]
