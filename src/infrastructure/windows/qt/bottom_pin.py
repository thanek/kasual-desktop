import ctypes
from ctypes import wintypes

from PyQt6.QtCore import QAbstractNativeEventFilter, QCoreApplication

_WM_WINDOWPOSCHANGING = 0x0046
_HWND_BOTTOM = 1
_HWND_TOPMOST = -1
_SWP_NOSIZE = 0x0001
_SWP_NOMOVE = 0x0002
_SWP_NOZORDER = 0x0004
_SWP_NOACTIVATE = 0x0010
_SWP_NOOWNERZORDER = 0x0200
_ONLY_THE_ORDER = _SWP_NOSIZE | _SWP_NOMOVE | _SWP_NOACTIVATE | _SWP_NOOWNERZORDER


class WindowPos(ctypes.Structure):
    _fields_ = [
        ("hwnd",            wintypes.HWND),
        ("hwndInsertAfter", wintypes.HWND),
        ("x",               ctypes.c_int),
        ("y",               ctypes.c_int),
        ("cx",              ctypes.c_int),
        ("cy",              ctypes.c_int),
        ("flags",           wintypes.UINT),
    ]


class BottomPin(QAbstractNativeEventFilter):
    """Keeps a window beneath all others. Windows would raise it along with every overlay it
    owns, and focus it when one of them closes unless it is disabled."""

    def __init__(self) -> None:
        super().__init__()
        self._pinned: int | None = None

    def pin(self, hwnd: int) -> None:
        if self._pinned is None:
            QCoreApplication.instance().installNativeEventFilter(self)
        self._pinned = hwnd
        ctypes.windll.user32.EnableWindow(wintypes.HWND(hwnd), False)
        _reorder(hwnd, _HWND_BOTTOM)

    def release(self) -> None:
        if self._pinned is None:
            return
        hwnd, self._pinned = self._pinned, None
        QCoreApplication.instance().removeNativeEventFilter(self)
        ctypes.windll.user32.EnableWindow(wintypes.HWND(hwnd), True)
        _reorder(hwnd, _HWND_TOPMOST)

    def nativeEventFilter(self, _event_type, message) -> tuple[bool, int]:
        msg = wintypes.MSG.from_address(int(message))
        if msg.message == _WM_WINDOWPOSCHANGING and msg.hWnd == self._pinned:
            keep_at_the_bottom(WindowPos.from_address(msg.lParam))
        return False, 0


def keep_at_the_bottom(position: WindowPos) -> None:
    position.hwndInsertAfter = _HWND_BOTTOM
    position.flags = (position.flags & ~_SWP_NOZORDER) | _SWP_NOOWNERZORDER


def _reorder(hwnd: int, after: int) -> None:
    ctypes.windll.user32.SetWindowPos(
        wintypes.HWND(hwnd), wintypes.HWND(after), 0, 0, 0, 0, _ONLY_THE_ORDER)
