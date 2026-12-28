"""Unit tests for TileSettings — the tile settings overlay that applies every pick at once."""

from unittest.mock import MagicMock

from PyQt6.QtCore import QCoreApplication, QEvent
import pytest

from kasual_kit.navigation import Event
from domain.shared.choice import Choice
from domain.input.vocabulary import GlobalTrigger, Trigger
from infrastructure.common.qt.overlays.tile_settings import TileSettings, _Group

TRIGGERS = (GlobalTrigger.NOT_CHOSEN, *Trigger)
COLORS = ["#aaaaaa", "#bbbbbb", "#cccccc", "#dddddd"]


def _make(mock_gamepad, colors=COLORS, color="#aaaaaa", trigger=GlobalTrigger.NOT_CHOSEN,
          minimizes_on_launch=False, on_color_changed=None, on_trigger_changed=None,
          on_minimize_on_launch_changed=None, on_closed=None):
    chosen = [trigger]

    def choose(picked):
        chosen[0] = picked
        if on_trigger_changed is not None:
            on_trigger_changed(picked)

    return TileSettings(
        app_name="Steam",
        colors=colors,
        color=color,
        recall_choices=lambda: [Choice(value, value, True, value == chosen[0]) for value in TRIGGERS],
        minimizes_on_launch=minimizes_on_launch,
        on_color_changed=on_color_changed or MagicMock(),
        on_trigger_changed=choose,
        on_minimize_on_launch_changed=on_minimize_on_launch_changed or MagicMock(),
        on_closed=on_closed or MagicMock(),
        gamepad=mock_gamepad,
        feedback=MagicMock(),
    )


def _press(overlay, *events):
    for event in events:
        overlay._handle_pad(event)


def _go_to_colors(overlay):
    _press(overlay, Event.SECTION_NEXT, Event.SECTION_NEXT)


def _go_to_minimize_on_launch(overlay):
    _press(overlay, Event.SECTION_NEXT)


def _pad(gamepad, *events):
    for event in events:
        gamepad.top_handler()(event)


class TestChoosingColor:
    def test_selecting_the_color_opens_the_picker_over_the_settings(self, mock_gamepad):
        overlay = _make(mock_gamepad)
        _go_to_colors(overlay)
        _press(overlay, Event.SELECT)
        assert overlay.picker is not None
        assert mock_gamepad.top_handler() == overlay.picker._handle_pad

    def test_the_picker_offers_only_the_palette(self, mock_gamepad):
        overlay = _make(mock_gamepad)
        _go_to_colors(overlay)
        _press(overlay, Event.SELECT)
        assert (overlay.picker.palette, overlay.picker._extras) == (tuple(COLORS), ())

    def test_picking_applies_the_color_at_once_and_returns_to_the_settings(self, mock_gamepad):
        on_color = MagicMock()
        overlay = _make(mock_gamepad, on_color_changed=on_color)
        _go_to_colors(overlay)
        _pad(mock_gamepad, Event.SELECT, Event.RIGHT, Event.SELECT)
        on_color.assert_called_once_with("#bbbbbb")
        assert (overlay.picker, overlay.color) == (None, "#bbbbbb")
        assert mock_gamepad.top_handler() == overlay._handle_pad

    def test_moving_the_cursor_applies_nothing(self, mock_gamepad):
        on_color = MagicMock()
        overlay = _make(mock_gamepad, on_color_changed=on_color)
        _go_to_colors(overlay)
        _pad(mock_gamepad, Event.SELECT, Event.RIGHT)
        on_color.assert_not_called()

    def test_choosing_the_current_color_applies_nothing(self, mock_gamepad):
        on_color = MagicMock()
        overlay = _make(mock_gamepad, on_color_changed=on_color)
        _go_to_colors(overlay)
        _pad(mock_gamepad, Event.SELECT, Event.SELECT)
        on_color.assert_not_called()

    def test_the_picker_starts_on_the_current_color(self, mock_gamepad):
        overlay = _make(mock_gamepad, color="#cccccc")
        _go_to_colors(overlay)
        _press(overlay, Event.SELECT)
        assert overlay.picker.color_under_cursor == "#cccccc"

    def test_a_color_outside_the_palette_starts_at_the_first_swatch(self, mock_gamepad):
        on_color = MagicMock()
        overlay = _make(mock_gamepad, color="#e50914", on_color_changed=on_color)
        _go_to_colors(overlay)
        _pad(mock_gamepad, Event.SELECT, Event.SELECT)
        on_color.assert_called_once_with("#aaaaaa")

    def test_backing_out_of_the_picker_keeps_the_color_and_the_settings(self, mock_gamepad):
        on_color, on_closed = MagicMock(), MagicMock()
        overlay = _make(mock_gamepad, on_color_changed=on_color, on_closed=on_closed)
        _go_to_colors(overlay)
        _pad(mock_gamepad, Event.SELECT, Event.RIGHT, Event.CANCEL)
        on_color.assert_not_called()
        on_closed.assert_not_called()
        assert mock_gamepad.top_handler() == overlay._handle_pad

    def test_clicking_the_color_opens_the_picker(self, mock_gamepad):
        overlay = _make(mock_gamepad)
        overlay._color_field.mousePressEvent(None)
        assert overlay.picker is not None

    def test_the_settings_close_cleanly_after_the_picker_is_gone(self, mock_gamepad):
        overlay = _make(mock_gamepad)
        _go_to_colors(overlay)
        _pad(mock_gamepad, Event.SELECT, Event.CANCEL)
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
        overlay.cancel()
        assert overlay._handle_pad not in mock_gamepad._stack

    def test_the_picker_leaves_with_the_settings(self, mock_gamepad):
        overlay = _make(mock_gamepad)
        overlay._color_field.mousePressEvent(None)
        picker = overlay.picker
        overlay.cancel()
        assert picker._handle_pad not in mock_gamepad._stack


class TestColorField:
    def test_names_a_palette_color_as_such(self, mock_gamepad):
        assert _make(mock_gamepad, color="#cccccc")._color_field.label == "From the palette"

    def test_names_a_color_from_outside_the_palette_as_custom(self, mock_gamepad):
        assert _make(mock_gamepad, color="#e50914")._color_field.label == "Custom"

    def test_a_picked_color_renames_it(self, mock_gamepad):
        overlay = _make(mock_gamepad, color="#e50914")
        _go_to_colors(overlay)
        _pad(mock_gamepad, Event.SELECT, Event.SELECT)
        assert overlay._color_field.label == "From the palette"


class TestChoosingRecallTrigger:
    def test_the_field_names_the_current_choice(self, mock_gamepad):
        assert _make(mock_gamepad, trigger=Trigger.HOME_HOLD)._recall_field.label == Trigger.HOME_HOLD

    def test_picking_from_the_list_applies_it_and_renames_the_field(self, mock_gamepad):
        on_trigger = MagicMock()
        overlay = _make(mock_gamepad, on_trigger_changed=on_trigger)
        _pad(mock_gamepad, Event.SELECT, Event.DOWN, Event.DOWN, Event.SELECT)
        on_trigger.assert_called_once_with(Trigger.HOME_HOLD)
        assert overlay._recall_field.label == Trigger.HOME_HOLD
        assert mock_gamepad.top_handler() == overlay._handle_pad

    def test_the_list_starts_on_the_current_choice(self, mock_gamepad):
        on_trigger = MagicMock()
        _make(mock_gamepad, trigger=Trigger.HOME_HOLD, on_trigger_changed=on_trigger)
        _pad(mock_gamepad, Event.SELECT, Event.DOWN, Event.SELECT)
        on_trigger.assert_called_once_with(Trigger.SELECT_START_PRESS)

    def test_picking_the_current_choice_applies_nothing(self, mock_gamepad):
        on_trigger = MagicMock()
        _make(mock_gamepad, on_trigger_changed=on_trigger)
        _pad(mock_gamepad, Event.SELECT, Event.SELECT)
        on_trigger.assert_not_called()

    def test_backing_out_of_the_list_applies_nothing(self, mock_gamepad):
        on_trigger = MagicMock()
        overlay = _make(mock_gamepad, on_trigger_changed=on_trigger)
        _pad(mock_gamepad, Event.SELECT, Event.DOWN, Event.CANCEL)
        on_trigger.assert_not_called()
        assert mock_gamepad.top_handler() == overlay._handle_pad

    def test_clicking_a_row_applies_it(self, mock_gamepad):
        on_trigger = MagicMock()
        overlay = _make(mock_gamepad, on_trigger_changed=on_trigger)
        overlay._recall_field.mousePressEvent(None)
        overlay._above._rows[-1].mousePressEvent(None)
        on_trigger.assert_called_once_with(Trigger.SELECT_START_HOLD)


class TestMinimizeOnLaunch:
    def test_selecting_it_turns_it_on_at_once(self, mock_gamepad):
        on_change = MagicMock()
        overlay = _make(mock_gamepad, on_minimize_on_launch_changed=on_change)
        _go_to_minimize_on_launch(overlay)
        _press(overlay, Event.SELECT)
        on_change.assert_called_once_with(True)

    def test_selecting_it_again_turns_it_off(self, mock_gamepad):
        on_change = MagicMock()
        overlay = _make(mock_gamepad, minimizes_on_launch=True,
                        on_minimize_on_launch_changed=on_change)
        _go_to_minimize_on_launch(overlay)
        _press(overlay, Event.SELECT)
        on_change.assert_called_once_with(False)

    def test_the_switch_shows_the_current_state(self, mock_gamepad):
        overlay = _make(mock_gamepad, minimizes_on_launch=True)
        assert overlay._minimize_on_launch_row.toggle.isChecked()

    def test_clicking_it_flips_it(self, mock_gamepad):
        on_change = MagicMock()
        overlay = _make(mock_gamepad, on_minimize_on_launch_changed=on_change)
        overlay._minimize_on_launch_row.click()
        on_change.assert_called_once_with(True)
        assert overlay._minimize_on_launch_row.toggle.isChecked()

    def test_sideways_does_not_flip_it(self, mock_gamepad):
        on_change = MagicMock()
        overlay = _make(mock_gamepad, on_minimize_on_launch_changed=on_change)
        _go_to_minimize_on_launch(overlay)
        _press(overlay, Event.LEFT, Event.RIGHT)
        on_change.assert_not_called()

    def test_flipping_it_leaves_the_recall_trigger_alone(self, mock_gamepad):
        on_trigger = MagicMock()
        overlay = _make(mock_gamepad, on_trigger_changed=on_trigger)
        _go_to_minimize_on_launch(overlay)
        _press(overlay, Event.SELECT)
        on_trigger.assert_not_called()


class TestNavigation:
    def test_starts_on_the_recall_section(self, mock_gamepad):
        assert _make(mock_gamepad)._active_group == _Group.RECALL

    @pytest.mark.parametrize("events, expected", [
        ([Event.SECTION_NEXT], _Group.MINIMIZE_ON_LAUNCH),
        ([Event.SECTION_NEXT] * 2, _Group.COLOR),
        ([Event.SECTION_NEXT] * 3, _Group.COLOR),
        ([Event.SECTION_NEXT, Event.SECTION_PREV], _Group.RECALL),
        ([Event.SECTION_PREV], _Group.RECALL),
        ([Event.UP], _Group.RECALL),
        ([Event.DOWN], _Group.MINIMIZE_ON_LAUNCH),
        ([Event.DOWN, Event.UP], _Group.RECALL),
        ([Event.DOWN, Event.DOWN], _Group.COLOR),
        ([Event.DOWN, Event.DOWN, Event.UP], _Group.MINIMIZE_ON_LAUNCH),
    ])
    def test_sections(self, mock_gamepad, events, expected):
        overlay = _make(mock_gamepad)
        _press(overlay, *events)
        assert overlay._active_group == expected


def _close_with_b(overlay):
    _press(overlay, Event.CANCEL)


def _close_with_a_click_outside(overlay):
    overlay._on_outside_click()


class TestClosing:
    def test_takes_the_pad_while_open(self, mock_gamepad):
        overlay = _make(mock_gamepad)
        assert overlay._handle_pad in mock_gamepad._stack

    @pytest.mark.parametrize("close", [
        _close_with_b, _close_with_a_click_outside,
    ])
    def test_closes_once_and_gives_the_pad_back(self, mock_gamepad, close):
        on_closed = MagicMock()
        overlay = _make(mock_gamepad, on_closed=on_closed)
        close(overlay)
        on_closed.assert_called_once_with()
        assert overlay._handle_pad not in mock_gamepad._stack

    def test_closing_does_not_undo_the_chosen_color(self, mock_gamepad):
        on_color = MagicMock()
        overlay = _make(mock_gamepad, on_color_changed=on_color)
        _go_to_colors(overlay)
        _pad(mock_gamepad, Event.SELECT, Event.RIGHT, Event.SELECT, Event.CANCEL)
        on_color.assert_called_once_with("#bbbbbb")

    def test_group_cancel_gives_the_pad_back_without_callbacks(self, mock_gamepad):
        on_closed = MagicMock()
        overlay = _make(mock_gamepad, on_closed=on_closed)
        overlay.cancel()
        assert overlay._handle_pad not in mock_gamepad._stack
        on_closed.assert_not_called()
