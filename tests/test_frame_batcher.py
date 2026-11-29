"""FrameBatcher: buttons go out at once, analog motion at most once per interval."""

import pytest

from domain.input.frame_batcher import FrameBatcher
from kasual_kit.pad_controls import PadButton
from kasual_kit.pad_frame import PadAnalog, PadFrame

INTERVAL = 0.1


def motion(value):
    return PadFrame(analogs={PadAnalog.RIGHT_X: value})


def test_first_motion_goes_out_at_once():
    batcher = FrameBatcher(INTERVAL)
    assert batcher.add(motion(0.5), now=0.0) == motion(0.5)


def test_motion_within_the_interval_waits():
    batcher = FrameBatcher(INTERVAL)
    batcher.add(motion(0.5), now=0.0)
    assert batcher.add(motion(0.6), now=0.05) is None
    assert batcher.due_in(now=0.05) == pytest.approx(0.05)


def test_waiting_motion_keeps_only_the_latest_value():
    batcher = FrameBatcher(INTERVAL)
    batcher.add(motion(0.5), now=0.0)
    batcher.add(motion(0.6), now=0.02)
    batcher.add(motion(0.0), now=0.04)
    assert batcher.take(now=0.1) == motion(0.0)


def test_a_button_takes_the_waiting_motion_with_it():
    batcher = FrameBatcher(INTERVAL)
    batcher.add(motion(0.5), now=0.0)
    batcher.add(motion(0.7), now=0.02)
    sent = batcher.add(PadFrame(pressed=[PadButton.SOUTH]), now=0.03)
    assert sent == PadFrame(pressed=[PadButton.SOUTH], analogs={PadAnalog.RIGHT_X: 0.7})


def test_nothing_waiting_means_nothing_due():
    batcher = FrameBatcher(INTERVAL)
    batcher.add(motion(0.5), now=0.0)
    assert batcher.due_in(now=0.01) is None
    assert batcher.take(now=0.2) is None

