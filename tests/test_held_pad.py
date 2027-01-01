"""Waiting for udev to give the physical pad back once its virtual stand-in is gone."""

import threading
import time

import pytest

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


def test_held_pad_is_named_by_the_mark_it_left(sysfs):
    _connected(sysfs, "event5", "Xbox Pad")
    assert held_pad.name_of_pad_held_by(held_pad.mark_of_held_pad("/dev/input/event5")) == "Xbox Pad"


def test_held_pad_already_unplugged_has_no_name(sysfs):
    assert held_pad.name_of_pad_held_by("kasual-desktop/event5") == ""
