import sys
from unittest.mock import patch

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "win32",
    reason="Tests Windows Win32/ctypes adapters; needs ctypes.windll",
)

from infrastructure.windows.qt import bottom_pin
from infrastructure.windows.qt.bottom_pin import BottomPin, WindowPos, keep_at_the_bottom

SWP_NOZORDER = 0x0004
HWND_BOTTOM = 1
HWND_TOPMOST = -1


def _order_and_enabled(windll):
    after = windll.user32.SetWindowPos.call_args.args[1].value
    return after, windll.user32.EnableWindow.call_args.args[1]


def test_a_pinned_window_goes_to_the_bottom_and_takes_no_focus(qapp):
    pin = BottomPin()
    with patch.object(bottom_pin.ctypes, "windll") as windll:
        pin.pin(0x10)
        assert _order_and_enabled(windll) == (HWND_BOTTOM, False)
        pin.release()


def test_a_released_window_is_topmost_again(qapp):
    pin = BottomPin()
    with patch.object(bottom_pin.ctypes, "windll") as windll:
        pin.pin(0x10)
        pin.release()
        after, enabled = _order_and_enabled(windll)
    assert after == bottom_pin.wintypes.HWND(HWND_TOPMOST).value
    assert enabled is True


def test_releasing_what_was_never_pinned_touches_nothing(qapp):
    with patch.object(bottom_pin.ctypes, "windll") as windll:
        BottomPin().release()
    windll.user32.SetWindowPos.assert_not_called()


def test_any_other_order_asked_for_is_turned_into_the_bottom():
    position = WindowPos(hwndInsertAfter=0, flags=SWP_NOZORDER)
    keep_at_the_bottom(position)
    assert position.hwndInsertAfter == HWND_BOTTOM
    assert not position.flags & SWP_NOZORDER
