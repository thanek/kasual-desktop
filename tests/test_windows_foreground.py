import ctypes
import sys
from unittest.mock import patch

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "win32",
    reason="Tests Windows Win32/ctypes adapters; needs ctypes.windll",
)

from infrastructure.windows.wm import foreground


def test_our_own_input_event_comes_before_asking_for_the_foreground():
    with patch.object(foreground.ctypes, "windll") as windll:
        foreground.take_foreground(0x1234)
    assert [call[0] for call in windll.user32.method_calls] == ["SendInput", "SetForegroundWindow"]
    assert windll.user32.SetForegroundWindow.call_args.args[0].value == 0x1234


def test_the_input_event_has_the_size_windows_expects():
    assert ctypes.sizeof(foreground._INPUT) == (40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28)


def test_a_refusal_is_logged(caplog):
    with patch.object(foreground.ctypes, "windll") as windll:
        windll.user32.SetForegroundWindow.return_value = 0
        foreground.take_foreground(0x1234)
    assert "refused the foreground" in caplog.text


def test_windows_of_other_processes_are_reported_as_they_come_forward():
    seen = []
    with patch.object(foreground.ctypes, "windll") as windll, \
         patch.object(foreground, "_callbacks_kept_from_garbage_collection", []):
        foreground.follow_other_windows(seen.append)
        first, last, _module, callback, *_, flags = windll.user32.SetWinEventHook.call_args.args
        callback(None, first, 0x1234, 0, 0, 0, 0)
        callback(None, first, None, 0, 0, 0, 0)
    assert seen == [0x1234]
    assert (first, last, flags) == (3, 3, 2)


def test_our_topmost_window_is_the_first_visible_one_of_ours():
    others, hidden, ours, lower = 0x1, 0x2, 0x3, 0x4
    with patch.object(foreground.ctypes, "windll") as windll, \
         patch.object(foreground, "is_ours", lambda hwnd: hwnd != others):
        windll.user32.IsWindowVisible.side_effect = lambda hwnd: hwnd.value != hidden

        def enumerate_windows(callback, _param):
            for hwnd in (others, hidden, ours, lower):
                if not callback(hwnd, 0):
                    return
        windll.user32.EnumWindows.side_effect = enumerate_windows
        assert foreground.our_topmost_window() == ours
