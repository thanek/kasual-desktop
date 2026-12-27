"""Bringing one of our windows to the foreground from the background.

Windows refuses SetForegroundWindow to a process that did not receive the last input
event, and a pad press is not one. An empty mouse event of our own makes us that
process; it moves nothing and presses nothing, so no application reacts to it.
"""

import ctypes
import logging
import os
from collections.abc import Callable
from ctypes import wintypes

logger = logging.getLogger(__name__)

_INPUT_MOUSE = 0
_EVENT_SYSTEM_FOREGROUND = 0x0003
_WINEVENT_SKIPOWNPROCESS = 0x0002

# WINFUNCTYPE exists only on Windows, and this module is imported on Linux too.
_callback_type = getattr(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE)
_EnumWindowsProc = _callback_type(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_WinEventProc = _callback_type(
    None, wintypes.HANDLE, wintypes.DWORD, wintypes.HWND, wintypes.LONG, wintypes.LONG,
    wintypes.DWORD, wintypes.DWORD)

# Windows calls these back for the process's lifetime; ctypes holds no reference of its own.
_kept_alive: list[object] = []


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
    # The mouse variant is the largest of the Win32 union, so the size is right without the rest.
    _fields_ = [("type", wintypes.DWORD), ("mi", _MOUSEINPUT)]


def take_foreground(hwnd: int) -> None:
    user32 = ctypes.windll.user32
    empty = _INPUT(type=_INPUT_MOUSE)
    user32.SendInput(1, ctypes.byref(empty), ctypes.sizeof(_INPUT))
    if not user32.SetForegroundWindow(wintypes.HWND(hwnd)):
        logger.warning("Windows refused the foreground to window 0x%x", hwnd)


def current_window() -> int:
    """The window in the foreground, or 0 while it is changing hands."""
    return ctypes.windll.user32.GetForegroundWindow() or 0


def is_ours(hwnd: int) -> bool:
    pid = wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
    return pid.value == os.getpid()


def follow_other_windows(on_front: Callable[[int], None]) -> None:
    """Report every window of another process that comes to the foreground, for as long
    as we run. Windows delivers it through the calling thread's message loop."""

    def _on_event(_hook, _event, hwnd, _object, _child, _thread, _time) -> None:
        if hwnd:
            on_front(hwnd)

    callback = _WinEventProc(_on_event)
    _kept_alive.append(callback)
    user32 = ctypes.windll.user32
    user32.SetWinEventHook.restype = wintypes.HANDLE
    if not user32.SetWinEventHook(_EVENT_SYSTEM_FOREGROUND, _EVENT_SYSTEM_FOREGROUND, None,
                                  callback, 0, 0, _WINEVENT_SKIPOWNPROCESS):
        logger.warning("Windows will not report which window is in the foreground")


def our_topmost_window() -> int | None:
    """The visible window of ours that lies above the others."""
    user32 = ctypes.windll.user32
    found: list[int] = []

    def _on_window(hwnd, _param) -> bool:
        if user32.IsWindowVisible(wintypes.HWND(hwnd)) and is_ours(hwnd):
            found.append(hwnd)
        return not found

    user32.EnumWindows(_EnumWindowsProc(_on_window), 0)   # goes from the top down
    return found[0] if found else None
