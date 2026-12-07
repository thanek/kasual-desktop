"""The hint bar follows the controls the player reached for last."""

from kasual_kit.glyph_set import KEYBOARD
from kasual_kit.pad_controls import PadFamily

from domain.input.controls_in_hand import ControlsInHand


class _View:
    def __init__(self):
        self.shown = []

    def show_glyphs_for(self, glyphs):
        self.shown.append(glyphs)


def _controls(pad_connected=True):
    view = _View()
    return ControlsInHand(view, pad_connected=pad_connected), view


def test_starts_with_the_pad_when_one_is_connected():
    _controls_, view = _controls(pad_connected=True)
    assert view.shown == [PadFamily.XBOX]


def test_starts_with_the_keyboard_without_a_pad():
    _controls_, view = _controls(pad_connected=False)
    assert view.shown == [KEYBOARD]


def test_a_key_switches_to_the_keyboard_and_the_pad_switches_back_to_its_family():
    controls, view = _controls()
    controls.pad_connected(PadFamily.PLAYSTATION)
    controls.keys_used()
    controls.pad_used()
    assert view.shown == [PadFamily.XBOX, PadFamily.PLAYSTATION, KEYBOARD, PadFamily.PLAYSTATION]


def test_staying_on_the_same_controls_redraws_nothing():
    controls, view = _controls()
    controls.pad_used()
    controls.keys_used()
    controls.keys_used()
    assert view.shown == [PadFamily.XBOX, KEYBOARD]


def test_losing_the_pad_leaves_the_keyboard():
    controls, view = _controls()
    controls.pad_disconnected()
    assert view.shown[-1] is KEYBOARD
