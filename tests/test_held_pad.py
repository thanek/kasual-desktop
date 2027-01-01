"""Waiting for udev to give the physical pad back once its virtual stand-in is gone."""

import sys
import threading
import time
from unittest.mock import MagicMock

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="udev is Linux-only")

from infrastructure.linux.input import held_pad


@pytest.fixture
def sysfs(tmp_path, monkeypatch):
    monkeypatch.setattr(held_pad, "_SYSFS_INPUT", tmp_path / "sysfs")
    monkeypatch.setattr(held_pad, "_RETURN_TIMEOUT_S", 0.3)
    return tmp_path / "sysfs"


def _connected(sysfs, event, name="Xbox Pad"):
    (sysfs / event / "device").mkdir(parents=True)
    (sysfs / event / "device" / "name").write_text(f"{name}\n")


def _seconds_waited_for(node):
    started = time.monotonic()
    held_pad.wait_for_return_of(str(node))
    return time.monotonic() - started


def test_hidden_pad_is_waited_for(sysfs, tmp_path):
    _connected(sysfs, "event5")
    node = tmp_path / "event5"
    threading.Timer(0.1, node.touch).start()
    assert 0.05 < _seconds_waited_for(node) < 0.3


def test_unplugged_pad_is_not_waited_for(sysfs, tmp_path):
    assert _seconds_waited_for(tmp_path / "event5") < 0.1


def test_pad_that_never_returns_does_not_block_for_good(sysfs, tmp_path):
    _connected(sysfs, "event5")
    assert 0.3 <= _seconds_waited_for(tmp_path / "event5") < 1


def _marked(sysfs, event, held):
    _connected(sysfs, event, held_pad.MARK_DEVICE_NAME)
    (sysfs / event / "device" / "phys").write_text(f"{held_pad.mark_of_held_pad(held)}\n")


def test_held_pad_is_named_by_its_mark(sysfs):
    _connected(sysfs, "event5", "Xbox Pad")
    _connected(sysfs, "event6", "Another Pad")
    _marked(sysfs, "event7", "/dev/input/event5")
    assert held_pad.names_of_held_pads() == ["Xbox Pad"]


def test_held_pad_already_unplugged_has_no_name(sysfs):
    _marked(sysfs, "event7", "/dev/input/event5")
    assert held_pad.names_of_held_pads() == []


class TestMark:
    @pytest.fixture
    def uinput(self, monkeypatch):
        uinput = MagicMock()
        monkeypatch.setattr(held_pad, "_UnopenedUInput", uinput)
        return uinput

    def test_udev_learns_which_pad_to_hide(self, uinput):
        held_pad.HeldPadMark.put_on("/dev/input/event5")
        assert uinput.call_args.kwargs == {"name": "kasual-held-pad", "phys": "kasual-desktop/event5"}

    def test_taking_it_off_waits_for_the_pad(self, uinput, sysfs, tmp_path):
        _connected(sysfs, "event5")
        node = tmp_path / "event5"
        mark = held_pad.HeldPadMark.put_on(str(node))
        uinput.return_value.close.side_effect = node.touch
        mark.take_off()
        assert node.exists()

    def test_pad_is_usable_even_when_it_cannot_be_hidden(self, uinput):
        uinput.side_effect = OSError("no uinput")
        held_pad.HeldPadMark.put_on("/dev/input/event5").take_off()
