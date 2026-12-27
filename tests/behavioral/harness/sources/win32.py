"""WindowSource for Windows: SetWinEventHook says when the window world changed, EnumWindows what it now is.

Pushed, not polled: a splash that lives between two polls never happened. The hooks are
delivered through this thread's message queue, which Qt's event loop drains.
"""

from __future__ import annotations

import ctypes
import os
from ctypes import wintypes

import psutil

from domain.catalog.web_kiosk import WINDOW_CLASS_VARIABLE
from tests.behavioral.harness import kd_client, processes
from tests.behavioral.harness.window_source import EventLog

_user32 = ctypes.WinDLL('user32')
_dwmapi = ctypes.WinDLL('dwmapi')
_EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_WinEventProc = ctypes.WINFUNCTYPE(
    None, wintypes.HANDLE, wintypes.DWORD, wintypes.HWND, wintypes.LONG, wintypes.LONG,
    wintypes.DWORD, wintypes.DWORD)
_user32.EnumWindows.argtypes = [_EnumWindowsProc, wintypes.LPARAM]
_user32.GetForegroundWindow.restype = wintypes.HWND
_user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
_user32.GetWindow.restype = wintypes.HWND
_user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
_user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
_user32.IsIconic.argtypes = [wintypes.HWND]
_user32.IsWindowVisible.argtypes = [wintypes.HWND]
_user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
_user32.MonitorFromWindow.restype = wintypes.HMONITOR
_user32.SetWinEventHook.argtypes = [
    wintypes.DWORD, wintypes.DWORD, wintypes.HMODULE, _WinEventProc,
    wintypes.DWORD, wintypes.DWORD, wintypes.UINT]
_user32.SetWinEventHook.restype = wintypes.HANDLE
_user32.UnhookWinEvent.argtypes = [wintypes.HANDLE]
_dwmapi.DwmGetWindowAttribute.argtypes = [
    wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]

_WATCHED = {
    0x0003: 'foreground',
    0x0016: 'minimize',
    0x0017: 'restore',
    0x8000: 'create',
    0x8001: 'destroy',
    0x8002: 'show',
    0x8003: 'hide',
    0x8004: 'reorder',
    0x800B: 'move',
    0x800C: 'title',
}
_WATCHED_RANGES = ((0x0003, 0x0003), (0x0016, 0x0017), (0x8000, 0x8004), (0x800B, 0x800C))
_WINDOW_ITSELF = 0
_OUT_OF_CONTEXT = 0
_NEAREST_MONITOR = 2
_OWNER = 4
_EXTENDED_STYLE = -20
_APP_WINDOW = 0x00040000
_TOOL_WINDOW = 0x00000080
_NO_ACTIVATE = 0x08000000
_CLOAKED = 14
_TITLE_AT_MOST = 512


class _MonitorInfo(ctypes.Structure):
    _fields_ = [('size', wintypes.DWORD), ('monitor', wintypes.RECT),
                ('work', wintypes.RECT), ('flags', wintypes.DWORD)]


def _title(hwnd: int) -> str:
    text = ctypes.create_unicode_buffer(_TITLE_AT_MOST)
    _user32.GetWindowTextW(hwnd, text, _TITLE_AT_MOST)
    return text.value


def _pid(hwnd: int) -> int:
    pid = wintypes.DWORD()
    _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def _is_cloaked(hwnd: int) -> bool:
    cloaked = wintypes.DWORD()
    _dwmapi.DwmGetWindowAttribute(hwnd, _CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
    return bool(cloaked.value)


def _is_an_apps_own(hwnd: int) -> bool:
    style = _user32.GetWindowLongW(hwnd, _EXTENDED_STYLE)
    if style & _APP_WINDOW:
        return True
    return not style & (_TOOL_WINDOW | _NO_ACTIVATE) and not _user32.GetWindow(hwnd, _OWNER)


def _rect(hwnd: int) -> wintypes.RECT:
    rect = wintypes.RECT()
    _user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return rect


def _covers_screen(hwnd: int) -> bool:
    window = _rect(hwnd)
    info = _MonitorInfo(size=ctypes.sizeof(_MonitorInfo))
    _user32.GetMonitorInfoW(
        wintypes.HMONITOR(_user32.MonitorFromWindow(hwnd, _NEAREST_MONITOR)), ctypes.byref(info))
    screen = info.monitor
    return (window.left <= screen.left and window.top <= screen.top
            and window.right >= screen.right and window.bottom >= screen.bottom)


def _visible_from_the_top() -> list[int]:
    found: list[int] = []

    def take(hwnd: int, _param: int) -> bool:
        if _user32.IsWindowVisible(hwnd) and not _is_cloaked(hwnd):
            found.append(hwnd)
        return True

    _user32.EnumWindows(_EnumWindowsProc(take), 0)
    return found


class _AppNames:
    def __init__(self) -> None:
        self._by_pid: dict[int, str] = {}

    def of(self, pid: int) -> str:
        if pid not in self._by_pid:
            try:
                self._by_pid[pid] = self._read(pid)
            except psutil.Error:
                return ''
        return self._by_pid[pid]

    @staticmethod
    def _read(pid: int) -> str:
        steam_app_id = processes.steam_app_id(pid)
        if steam_app_id:
            return f'steam_app_{steam_app_id}'
        name = os.path.splitext(psutil.Process(pid).name())[0].lower()
        if name == 'firefox':
            return processes.environment(pid).get(WINDOW_CLASS_VARIABLE, name)
        return name


def windows_from_the_top(names: _AppNames | None = None) -> list[dict]:
    names = names or _AppNames()
    focused = _user32.GetForegroundWindow()
    return [{
        'id': str(hwnd),
        'title': _title(hwnd),
        'app_id': names.of(_pid(hwnd)),
        'pid': _pid(hwnd),
        'focused': hwnd == focused,
        'fullscreen': False,
        'covers_screen': _covers_screen(hwnd),
        'minimized': bool(_user32.IsIconic(hwnd)),
        'an_apps_own': _is_an_apps_own(hwnd),
    } for hwnd in _visible_from_the_top()]


def stack_beside_kd(windows: list[dict], kd_pid: int | None) -> list[dict]:
    kd_has_the_focus = any(window['pid'] == kd_pid and window['focused'] for window in windows)
    others = [window for window in windows if window['pid'] != kd_pid and window['an_apps_own']]
    next_after_kd = next((window for window in others if not window['minimized']), None)
    return [{**window, 'right_beneath_kd': kd_has_the_focus and window is next_after_kd}
            for window in others]


class Win32WindowSource(EventLog):
    def __init__(self) -> None:
        super().__init__()
        self._names = _AppNames()
        self._kd_pid = kd_client.running_pid()
        self._callback = _WinEventProc(self._on_event)
        self._hooks: list[int] = []

    def start(self, timeout_s: float) -> None:
        for first, last in _WATCHED_RANGES:
            hook = _user32.SetWinEventHook(
                first, last, None, self._callback, 0, 0, _OUT_OF_CONTEXT)
            if not hook:
                raise TimeoutError('Windows will not report its window events')
            self._hooks.append(hook)
        self.append('init', '', self._stack())

    def stop(self) -> None:
        for hook in self._hooks:
            _user32.UnhookWinEvent(hook)
        self._hooks.clear()

    def _stack(self) -> list[dict]:
        return stack_beside_kd(windows_from_the_top(self._names), self._kd_pid)

    def _on_event(self, _hook, event, hwnd, changed, _child, _thread, _at) -> None:
        if event not in _WATCHED or changed != _WINDOW_ITSELF or not hwnd:
            return
        stack = self._stack()
        if stack != self.last_stack():
            self.append(_WATCHED[event], str(hwnd), stack)
