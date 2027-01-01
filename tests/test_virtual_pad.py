"""What the launched app sees on the pad Kasual Desktop puts in place of the physical one."""

import sys
import types
from unittest.mock import MagicMock, patch

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="the virtual pad is Linux-only")

from evdev import ecodes as e

from infrastructure.linux.input.pad_layout import pad_layout
from infrastructure.linux.input.virtual_pad import VirtualPad
from real_pads import DUALSHOCK_4

HELD_PAD = "/dev/input/event987654"


class _RecordedUInput:
    def __init__(self):
        self.device = None
        self.written = []

    def write(self, event_type, code, value):
        self.written.append((event_type, code, value))

    def syn(self):
        self.written.append("syn")


@pytest.fixture
def uinput():
    return _RecordedUInput()


@pytest.fixture
def pad(uinput):
    return VirtualPad(uinput, pad_layout(DUALSHOCK_4, "playstation"), MagicMock(), HELD_PAD)


def _forward(pad, event_type, code, value):
    pad.forward(types.SimpleNamespace(type=event_type, code=code, value=value))


def _written_on_letting_go(pad, uinput):
    uinput.written.clear()
    pad.let_go()
    return uinput.written


class TestForwarding:
    def test_events_pass_unchanged(self, pad, uinput):
        _forward(pad, e.EV_ABS, e.ABS_X, 17)
        pad.end_frame()
        assert uinput.written == [(e.EV_ABS, e.ABS_X, 17), "syn"]

    def test_click_is_a_press_and_a_release(self, pad, uinput):
        pad.click(e.BTN_MODE)
        assert uinput.written == [(e.EV_KEY, e.BTN_MODE, 1), "syn", (e.EV_KEY, e.BTN_MODE, 0), "syn"]


class TestLettingGo:
    def test_held_button_is_released(self, pad, uinput):
        _forward(pad, e.EV_KEY, e.BTN_SOUTH, 1)
        assert _written_on_letting_go(pad, uinput) == [(e.EV_KEY, e.BTN_SOUTH, 0), "syn"]

    def test_tilted_stick_returns_to_the_middle(self, pad, uinput):
        _forward(pad, e.EV_ABS, e.ABS_X, 255)
        assert _written_on_letting_go(pad, uinput) == [(e.EV_ABS, e.ABS_X, 128), "syn"]

    def test_pulled_trigger_returns_to_zero(self, pad, uinput):
        _forward(pad, e.EV_ABS, e.ABS_RZ, 200)
        assert _written_on_letting_go(pad, uinput) == [(e.EV_ABS, e.ABS_RZ, 0), "syn"]

    def test_button_released_in_the_app_is_left_alone(self, pad, uinput):
        _forward(pad, e.EV_KEY, e.BTN_SOUTH, 1)
        _forward(pad, e.EV_KEY, e.BTN_SOUTH, 0)
        assert _written_on_letting_go(pad, uinput) == []

    def test_second_time_has_nothing_to_let_go_of(self, pad, uinput):
        _forward(pad, e.EV_KEY, e.BTN_SOUTH, 1)
        pad.let_go()
        assert _written_on_letting_go(pad, uinput) == []

    def test_axis_of_unknown_meaning_is_left_alone(self, pad, uinput):
        _forward(pad, e.EV_ABS, e.ABS_MISC, 5)
        assert _written_on_letting_go(pad, uinput) == []


class TestClosing:
    def test_failure_to_close_is_not_fatal(self):
        broken = MagicMock()
        broken.close.side_effect = OSError("gone")
        VirtualPad(broken, pad_layout(DUALSHOCK_4, "playstation"), MagicMock(), HELD_PAD).close()


class TestMirroring:
    @staticmethod
    def _mirrored_with(device):
        with patch("infrastructure.linux.input.virtual_pad.UInput.from_device") as from_device:
            VirtualPad.mirroring(device, pad_layout(DUALSHOCK_4, "playstation"))
        return from_device.call_args.kwargs

    @staticmethod
    def _device(capabilities, effects):
        device = MagicMock(ff_effects_count=effects, path=HELD_PAD)
        device.capabilities.return_value = capabilities
        return device

    def test_steam_does_not_take_it_for_another_pad_of_the_physical_model(self):
        mirrored = self._mirrored_with(self._device(DUALSHOCK_4, effects=0))
        assert not {"vendor", "product"} & mirrored.keys()

    def test_udev_learns_which_pad_to_hide(self):
        mirrored = self._mirrored_with(self._device(DUALSHOCK_4, effects=0))
        assert mirrored["phys"] == "kasual-desktop/event987654"

    def test_vibrating_pad_offers_vibrations(self):
        device = self._device({**DUALSHOCK_4, e.EV_FF: [e.FF_RUMBLE]}, effects=16)
        assert e.EV_FF not in self._mirrored_with(device)["filtered_types"]

    def test_pad_without_motors_offers_none(self):
        assert e.EV_FF in self._mirrored_with(self._device(DUALSHOCK_4, effects=0))["filtered_types"]
