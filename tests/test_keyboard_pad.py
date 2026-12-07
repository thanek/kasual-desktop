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
