"""The keys the harness presses on Windows, checked without pressing any."""

import sys

import pytest

if sys.platform != 'win32':
    pytest.skip('SendInput exists only on Windows', allow_module_level=True)

from tests.behavioral.harness import send_input_keyboard as mod


@pytest.fixture
def sent(monkeypatch):
    events = []
    monkeypatch.setattr(mod, '_send', lambda key, flags: events.append((key, flags)))
    monkeypatch.setattr(mod.time, 'sleep', lambda _seconds: None)
    return events


def test_a_press_goes_down_and_comes_back_up(sent):
    mod.SendInputKeyboard().right()
    assert sent == [(mod.Key.RIGHT, 0), (mod.Key.RIGHT, mod._RELEASED)]


def test_presses_are_kept_for_the_artifact(sent):
    keyboard = mod.SendInputKeyboard()
    keyboard.up()
    keyboard.escape()
    assert [entry['press'] for entry in keyboard.presses] == ['UP', 'ESCAPE']


def test_the_event_has_the_size_windows_expects():
    assert mod.ctypes.sizeof(mod._Input) == 40
