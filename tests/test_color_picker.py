"""The colour picker offered over a colour field: the palette, and extra choices when the field has them."""

from unittest.mock import MagicMock

from PyQt6.QtWidgets import QPushButton

from infrastructure.common.qt.overlays.color_picker import ColorExtra, ColorPicker
from kasual_kit.navigation import Event

PALETTE = tuple(f"#{i:02x}{i:02x}{i:02x}" for i in range(12))
EXTRAS = (ColorExtra("system", "System"), ColorExtra("default", "Default", "#88c0d0"))


def _picker(mock_gamepad, chosen=PALETTE[0], extras=()):
    picked, closed = [], []
    picker = ColorPicker("Colour", PALETTE, chosen, picked.append, mock_gamepad, MagicMock(),
                         extras=extras)
    picker.closed.connect(lambda: closed.append(True))
    return picker, picked, closed


def _press(picker, *events):
    for event in events:
        picker._handle_pad(event)


def _swatches(picker):
    return picker._swatches.findChildren(QPushButton)


class TestPaletteOnly:
    def test_offers_no_extras(self, mock_gamepad):
        picker, *_ = _picker(mock_gamepad)
        assert picker._extra_buttons == []

    def test_starts_on_the_chosen_swatch(self, mock_gamepad):
        picker, picked, _closed = _picker(mock_gamepad, PALETTE[11])
        _press(picker, Event.SELECT)
        assert picked == [PALETTE[11]]

    def test_up_from_the_top_row_stays_in_the_palette(self, mock_gamepad):
        picker, *_ = _picker(mock_gamepad, PALETTE[2])
        _press(picker, Event.UP, Event.SECTION_PREV)
        assert picker.focused_section == "palette"

    def test_down_from_the_bottom_row_goes_nowhere(self, mock_gamepad):
        picker, picked, _closed = _picker(mock_gamepad, PALETTE[11])
        _press(picker, Event.DOWN, Event.SELECT)
        assert picked == [PALETTE[11]]

    def test_picking_closes_before_handing_the_colour_on(self, mock_gamepad):
        picker, picked, closed = _picker(mock_gamepad)
        _press(picker, Event.RIGHT, Event.SELECT)
        assert (picked, closed) == ([PALETTE[1]], [True])
        assert picker._handle_pad not in mock_gamepad._stack

    def test_clicking_a_swatch_picks_it(self, mock_gamepad):
        picker, picked, _closed = _picker(mock_gamepad)
        _swatches(picker)[4].click()
        assert picked == [PALETTE[4]]

    def test_cancel_closes_without_picking(self, mock_gamepad):
        picker, picked, closed = _picker(mock_gamepad)
        _press(picker, Event.CANCEL)
        assert (picked, closed) == ([], [True])


class TestWithExtras:
    def test_starts_on_the_chosen_extra(self, mock_gamepad):
        picker, *_ = _picker(mock_gamepad, "default", EXTRAS)
        assert (picker.focused_section, picker.color_under_cursor) == ("extras", "default")

    def test_left_and_right_walk_the_extras(self, mock_gamepad):
        picker, picked, _closed = _picker(mock_gamepad, "system", EXTRAS)
        _press(picker, Event.RIGHT, Event.SELECT)
        assert picked == ["default"]

    def test_down_from_the_extras_reaches_the_palette(self, mock_gamepad):
        picker, picked, _closed = _picker(mock_gamepad, "system", EXTRAS)
        _press(picker, Event.DOWN, Event.RIGHT, Event.SELECT)
        assert picked == [PALETTE[1]]

    def test_up_from_the_top_row_returns_to_the_extras(self, mock_gamepad):
        picker, *_ = _picker(mock_gamepad, PALETTE[2], EXTRAS)
        _press(picker, Event.UP)
        assert picker.focused_section == "extras"

    def test_the_bumpers_jump_between_them(self, mock_gamepad):
        picker, *_ = _picker(mock_gamepad, PALETTE[2], EXTRAS)
        _press(picker, Event.SECTION_PREV)
        assert picker.focused_section == "extras"
        _press(picker, Event.SECTION_NEXT)
        assert picker.color_under_cursor == PALETTE[2]

    def test_clicking_an_extra_picks_it(self, mock_gamepad):
        picker, picked, closed = _picker(mock_gamepad, PALETTE[0], EXTRAS)
        picker._extra_buttons[1].click()
        assert (picked, closed) == (["default"], [True])

    def test_an_extra_with_a_colour_shows_it(self, mock_gamepad):
        picker, *_ = _picker(mock_gamepad, extras=EXTRAS)
        assert [button.icon().isNull() for button in picker._extra_buttons] == [True, False]
