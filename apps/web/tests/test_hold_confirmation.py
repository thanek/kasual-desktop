import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))

from kasual_kit.pad_controls import PadButton
from kasual_kit.pad_frame import PadAnalog, PadFrame

from hold_confirmation import HoldConfirmation


@pytest.fixture
def confirmation(qtbot):
    return HoldConfirmation(confirm=lambda: None)


def test_a_held_button_is_confirmed_until_it_is_released(confirmation):
    confirmation.follow(PadFrame(pressed=[PadButton.SOUTH]))
    assert confirmation.is_confirming

    confirmation.follow(PadFrame(released=[PadButton.SOUTH]))
    assert not confirmation.is_confirming


def test_a_held_direction_is_confirmed_until_it_returns_to_rest(confirmation):
    confirmation.follow(PadFrame(analogs={PadAnalog.DPAD_Y: -1.0}))
    assert confirmation.is_confirming

    confirmation.follow(PadFrame(analogs={PadAnalog.DPAD_Y: 0.0}))
    assert not confirmation.is_confirming


def test_a_drifting_stick_is_not_a_hold(confirmation):
    confirmation.follow(PadFrame(analogs={PadAnalog.LEFT_X: 0.1}))

    assert not confirmation.is_confirming


def test_one_of_two_held_buttons_keeps_the_confirmation_going(confirmation):
    confirmation.follow(PadFrame(pressed=[PadButton.SOUTH, PadButton.TL]))
    confirmation.follow(PadFrame(released=[PadButton.SOUTH]))

    assert confirmation.is_confirming


def test_a_hold_ends_when_kasual_desktop_takes_the_pad(confirmation):
    confirmation.follow(PadFrame(pressed=[PadButton.SOUTH]))
    confirmation.follow_the_pad_holder(False)
    assert confirmation.is_confirming

    confirmation.follow_the_pad_holder(True)
    assert not confirmation.is_confirming


def test_a_hold_is_confirmed_repeatedly(qtbot):
    confirmed = []
    confirmation = HoldConfirmation(confirm=lambda: confirmed.append(True))
    confirmation.follow(PadFrame(pressed=[PadButton.SOUTH]))

    qtbot.waitUntil(lambda: len(confirmed) >= 2)
