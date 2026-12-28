import ctypes
import logging
import os
from collections.abc import Callable
from ctypes import wintypes

logger = logging.getLogger(__name__)

_INPUT_MOUSE = 0
_MONITOR_DEFAULTTONULL = 0
_EVENT_SYSTEM_FOREGROUND = 0x0003
_WINEVENT_SKIPOWNPROCESS = 0x0002
_SWP_NOSIZE = 0x0001
_SWP_NOMOVE = 0x0002
_SWP_NOACTIVATE = 0x0010
_SWP_ASYNCWINDOWPOS = 0x4000

_callback_type_importable_on_linux = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)
_EnumWindowsProc = _callback_type_importable_on_linux(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_WinEventProc = _callback_type_importable_on_linux(
    None, wintypes.HANDLE, wintypes.DWORD, wintypes.HWND, wintypes.LONG, wintypes.LONG,
    wintypes.DWORD, wintypes.DWORD)

_callbacks_kept_from_garbage_collection: list[object] = []


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx",          wintypes.LONG),
        ("dy",          wintypes.LONG),
        ("mouseData",   wintypes.DWORD),
        ("dwFlags",     wintypes.DWORD),
        ("time",        wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("mi", _MOUSEINPUT)]


def take_foreground(hwnd: int) -> None:
    user32 = ctypes.windll.user32
    _become_the_process_with_the_last_input()
    if not user32.SetForegroundWindow(wintypes.HWND(hwnd)):
        logger.warning("Windows refused the foreground to window 0x%x", hwnd)


def put_beneath(hwnd: int, other: int) -> None:
    if not ctypes.windll.user32.SetWindowPos(
            wintypes.HWND(hwnd), wintypes.HWND(other), 0, 0, 0, 0,
            _SWP_NOSIZE | _SWP_NOMOVE | _SWP_NOACTIVATE | _SWP_ASYNCWINDOWPOS):
        logger.debug("Windows would not put window 0x%x beneath 0x%x", hwnd, other)


def _become_the_process_with_the_last_input() -> None:
    # Windows refuses SetForegroundWindow to any other process; an empty mouse event has no effect.
    empty = _INPUT(type=_INPUT_MOUSE)
    ctypes.windll.user32.SendInput(1, ctypes.byref(empty), ctypes.sizeof(_INPUT))


def current_window() -> int:
    return ctypes.windll.user32.GetForegroundWindow() or 0


def is_open(hwnd: int) -> bool:
    return bool(ctypes.windll.user32.IsWindow(wintypes.HWND(hwnd)))


def is_ours(hwnd: int) -> bool:
    pid = wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
    return pid.value == os.getpid()


def window_class(hwnd: int) -> str:
    name = ctypes.create_unicode_buffer(256)
    ctypes.windll.user32.GetClassNameW(wintypes.HWND(hwnd), name, 256)
    return name.value


def is_on_screen(hwnd: int) -> bool:
    user32 = ctypes.windll.user32
    return bool(user32.IsWindowVisible(wintypes.HWND(hwnd))
                and user32.MonitorFromWindow(wintypes.HWND(hwnd), _MONITOR_DEFAULTTONULL))


def follow_other_windows(on_front: Callable[[int], None]) -> None:
    def _on_event(_hook, _event, hwnd, _object, _child, _thread, _time) -> None:
        if hwnd:
            on_front(hwnd)

    callback = _WinEventProc(_on_event)
    _callbacks_kept_from_garbage_collection.append(callback)
    user32 = ctypes.windll.user32
    user32.SetWinEventHook.restype = wintypes.HANDLE
    if not user32.SetWinEventHook(_EVENT_SYSTEM_FOREGROUND, _EVENT_SYSTEM_FOREGROUND, None,
                                  callback, 0, 0, _WINEVENT_SKIPOWNPROCESS):
        logger.warning("Windows will not report which window is in the foreground")


def our_topmost_window() -> int | None:
    user32 = ctypes.windll.user32
    found: list[int] = []

    def _stop_at_first_of_ours_from_the_top(hwnd, _param) -> bool:
        if user32.IsWindowVisible(wintypes.HWND(hwnd)) and is_ours(hwnd):
            found.append(hwnd)
        return not found

    user32.EnumWindows(_EnumWindowsProc(_stop_at_first_of_ours_from_the_top), 0)
    return found[0] if found else None
