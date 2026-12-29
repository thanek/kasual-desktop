"""The keyboard drives every screen the way the pad does, through the pad's own handler stack."""

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QPlainTextEdit, QScrollArea, QVBoxLayout, QWidget

from domain.navigation import hints
from infrastructure.common.qt.ui.keyboard_pad import KeyboardPad
from kasual_kit.glyphs import keyboard_key
from kasual_kit.hints import Button, Hints
from kasual_kit.keyboard import KEY_EVENTS
from kasual_kit.navigation import Event
from kasual_kit.pad_interpreter import PAD_EVENTS
from tests.test_configuration_overlay import MONITORS, FakeAutostart, FakeDisplays, _overlay


@pytest.fixture
def keyboard(mock_gamepad, qapp):
    keyboard = KeyboardPad(mock_gamepad, qapp)
    yield keyboard
    qapp.removeEventFilter(keyboard)
    keyboard.deleteLater()


@pytest.fixture
def heard(mock_gamepad):
    events = []
    mock_gamepad.push_handler(events.append)
    return events


def _shown(widget, qapp):
    widget.show()
    widget.activateWindow()
    qapp.processEvents()
    return widget


def _press(widget, key):
    QTest.keyClick(widget, key)


def test_every_pad_event_has_a_key():
    assert PAD_EVENTS <= set(KEY_EVENTS.values())


def _buttons_in(hint_set: Hints) -> set[Button]:
    shown = [hint_set.overlay, *hint_set.actions, *hint_set.bumpers, *hint_set.triggers]
    return {hint.button for hint in shown if hint is not None}


def test_every_button_a_screen_hints_at_has_a_key():
    every_hint_set = [value for value in vars(hints).values() if isinstance(value, Hints)]
    hinted = set().union(*map(_buttons_in, every_hint_set))
    drawn_as_icons = {Button.HOME, Button.START}
    assert {button for button in hinted - drawn_as_icons if keyboard_key(button) is None} == set()


def test_space_stands_for_the_actions_button():
    assert KEY_EVENTS[Qt.Key.Key_Space] is Event.ACTIONS


def test_a_key_reaches_the_screen_that_holds_the_pad(keyboard, heard, qapp):
    window = _shown(QWidget(), qapp)
    _press(window, Qt.Key.Key_Down)
    assert heard == [Event.DOWN]


def test_a_focused_scroll_area_does_not_swallow_the_arrows(keyboard, heard, qapp):
    window = QWidget()
    QVBoxLayout(window).addWidget(QScrollArea())
    _shown(window, qapp)
    _press(window.focusWidget(), Qt.Key.Key_Up)
    assert heard == [Event.UP]


def test_a_key_tells_the_keyboard_is_in_hand(keyboard, heard, qapp):
    used = []
    keyboard.on_keys_used(lambda: used.append("keys"))
    window = _shown(QWidget(), qapp)
    _press(window, Qt.Key.Key_Down)
    _press(window, Qt.Key.Key_A)
    assert used == ["keys"]


def test_the_pad_is_in_hand_only_when_pressed_not_when_the_keyboard_injects(mock_gamepad, heard):
    used = []
    mock_gamepad.on_pad_used(lambda: used.append("pad"))
    mock_gamepad.inject(Event.DOWN)
    mock_gamepad._hop_nav(Event.UP)
    assert (used, heard) == (["pad"], [Event.DOWN, Event.UP])


def test_keys_without_a_pad_meaning_pass_through(keyboard, heard, qapp):
    window = _shown(QWidget(), qapp)
    _press(window, Qt.Key.Key_A)
    assert heard == []


def test_a_text_field_keeps_its_keys(keyboard, heard, qapp):
    text = _shown(QPlainTextEdit(), qapp)
    text.setFocus()
    _press(text, Qt.Key.Key_Down)
    assert heard == []


def test_escape_cancels_unless_told_otherwise(keyboard, heard, qapp):
    window = _shown(QWidget(), qapp)
    _press(window, Qt.Key.Key_Escape)
    keyboard.let_escape_mean(lambda: Event.ESCAPE_HOME)
    _press(window, Qt.Key.Key_Escape)
    assert heard == [Event.CANCEL, Event.ESCAPE_HOME]


def test_the_configuration_walks_its_tabs_and_sections_from_the_keyboard(
        keyboard, mock_gamepad, qapp):
    overlay = _shown(_overlay(mock_gamepad, FakeDisplays(MONITORS), autostart=FakeAutostart()), qapp)
    for key in (Qt.Key.Key_Down, Qt.Key.Key_Up, Qt.Key.Key_Right, Qt.Key.Key_Down):
        _press(overlay.focusWidget() or overlay, key)
    assert (overlay._tab_cursor.index, overlay._in_section, overlay._row_cursor.index) == (0, True, 1)


class TestSpaceOnASwitch:
    def _press_space(self, overlay, qapp):
        _press(_shown(overlay, qapp), Qt.Key.Key_Space)

    def test_flips_an_app_to_add_and_leaves_the_list_open(self, keyboard, mock_gamepad, qapp):
        from tests.test_add_app_overlay import _overlay as add_app_overlay
        overlay, shelf = add_app_overlay(mock_gamepad)
        self._press_space(overlay, qapp)
        assert shelf.flips == ["steam"]
        assert mock_gamepad.top_handler() == overlay._handle_pad

    def test_flips_the_switch_among_the_tile_settings_only(self, keyboard, mock_gamepad, qapp):
        from tests.test_tile_settings import _make
        flipped = []
        overlay = _make(mock_gamepad, on_minimize_on_launch_changed=flipped.append)
        self._press_space(overlay, qapp)
        assert (flipped, overlay.picker) == ([], None)
        mock_gamepad.inject(Event.DOWN)
        self._press_space(overlay, qapp)
        assert flipped == [True]

    def test_flips_a_library_whose_options_stay_behind_the_button(
            self, keyboard, mock_gamepad, qapp):
        from domain.input.recall_shortcut import RecallShortcut, UnsavedRecallShortcut
        from domain.provisioning.library_shortcuts import LibraryShortcuts, UnsavedLibraryShortcuts
        from tests.test_configuration_overlay import TestLibrariesSection
        shortcuts = LibraryShortcuts(UnsavedLibraryShortcuts(), RecallShortcut(UnsavedRecallShortcut()))
        overlay, _preference = TestLibrariesSection()._overlay(mock_gamepad, shortcuts=shortcuts)
        was_on = overlay.focus_is_on_a_switch() and TestLibrariesSection._shown(overlay)[0][1]
        self._press_space(overlay, qapp)
        assert was_on and TestLibrariesSection._shown(overlay)[0][1] is False
        assert overlay.hints is hints.CONFIGURATION_SWITCH_WITH_OPTIONS

        mock_gamepad.inject(Event.RIGHT)
        assert overlay.hints is hints.CONFIGURATION_WITH_OPTIONS
        self._press_space(overlay, qapp)
        assert mock_gamepad.top_handler() != overlay._handle_pad

    def test_the_pad_button_still_means_actions(self, keyboard, mock_gamepad, qapp):
        from tests.test_add_app_overlay import _overlay as add_app_overlay
        closed = []
        overlay, shelf = add_app_overlay(mock_gamepad, closed=closed)
        _shown(overlay, qapp)
        mock_gamepad._hop_nav(Event.ACTIONS)
        assert (shelf.flips, closed) == ([], [1])
