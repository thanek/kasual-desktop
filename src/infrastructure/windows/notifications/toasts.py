"""The toasts Windows shows right now, read and closed through UI Automation."""

import ctypes
import functools
from collections.abc import Iterator
from ctypes import wintypes
from dataclasses import dataclass
from typing import Any

_WINDOW_CLASS = "Windows.UI.Core.CoreWindow"
_HOST = "shellexperiencehost.exe"
_DWMWA_CLOAKED = 14
_UI_AUTOMATION = "{ff48dba4-60ef-4201-aa87-54103eef594e}"
_AUTOMATION_ID_PROPERTY = 30011
_INVOKE_PATTERN = 10000
_TITLE = "Title"
_MOVE_TO_ACTION_CENTER = "DismissButton"


@dataclass(frozen=True)
class ToastWindow:
    handle: int

    def titles(self) -> list[str]:
        try:
            return [element.CurrentName for element in self._elements(_TITLE)]
        except _gone_meanwhile():
            return []

    def move_first_to_action_center(self) -> bool:
        try:
            button = next(iter(self._elements(_MOVE_TO_ACTION_CENTER)), None)
            if button is None:
                return False
            pattern = button.GetCurrentPattern(_INVOKE_PATTERN)
            pattern.QueryInterface(_ui_automation_types().IUIAutomationInvokePattern).Invoke()
        except _gone_meanwhile():
            return False
        return True

    def _elements(self, automation_id: str) -> list[Any]:
        automation = _ui_automation()
        found = automation.ElementFromHandle(self.handle).FindAll(
            _ui_automation_types().TreeScope_Descendants,
            automation.CreatePropertyCondition(_AUTOMATION_ID_PROPERTY, automation_id))
        return [found.GetElement(index) for index in range(found.Length)]


def toast_windows() -> list[ToastWindow]:
    return [ToastWindow(handle) for handle in _core_windows()
            if _is_on_screen(handle) and _belongs_to_the_shell(handle)]


def _core_windows() -> Iterator[int]:
    find_next = ctypes.windll.user32.FindWindowExW
    find_next.restype = wintypes.HWND
    handle = None
    while handle := find_next(None, wintypes.HWND(handle), _WINDOW_CLASS, None):
        yield handle


def _is_on_screen(handle: int) -> bool:
    cloaked = wintypes.DWORD()
    ctypes.windll.dwmapi.DwmGetWindowAttribute(
        wintypes.HWND(handle), _DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
    return bool(ctypes.windll.user32.IsWindowVisible(wintypes.HWND(handle))) and not cloaked.value


def _belongs_to_the_shell(handle: int) -> bool:
    import psutil
    pid = wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(wintypes.HWND(handle), ctypes.byref(pid))
    try:
        return psutil.Process(pid.value).name().lower() == _HOST
    except psutil.Error:
        return False


def _gone_meanwhile() -> tuple[type[Exception], ...]:
    from comtypes import COMError
    return COMError, OSError


@functools.cache
def _ui_automation_types() -> Any:
    from comtypes.client import GetModule
    return GetModule("UIAutomationCore.dll")


def _ui_automation() -> Any:
    from comtypes.client import CreateObject
    return CreateObject(_UI_AUTOMATION, interface=_ui_automation_types().IUIAutomation)
