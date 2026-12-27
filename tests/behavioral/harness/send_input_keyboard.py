"""Keys pressed through SendInput: Windows hands them to whichever window has the focus, like a real keyboard's."""

import ctypes
import time
from ctypes import wintypes
from enum import IntEnum

_KEYBOARD = 1
_RELEASED = 0x0002
_EXTENDED = 0x0001
_HOLD_S = 0.08
_BETWEEN_PRESSES_S = 0.15


class Key(IntEnum):
    ESCAPE = 0x1B
    LEFT = 0x25
    UP = 0x26
    RIGHT = 0x27
    DOWN = 0x28


class _KeyboardInput(ctypes.Structure):
    _fields_ = [('key', wintypes.WORD), ('scan', wintypes.WORD), ('flags', wintypes.DWORD),
                ('time', wintypes.DWORD), ('extra', ctypes.c_size_t)]


class _MouseInput(ctypes.Structure):
    _fields_ = [('dx', wintypes.LONG), ('dy', wintypes.LONG), ('data', wintypes.DWORD),
                ('flags', wintypes.DWORD), ('time', wintypes.DWORD), ('extra', ctypes.c_size_t)]


class _AnyInput(ctypes.Union):
    _fields_ = [('keyboard', _KeyboardInput), ('mouse', _MouseInput)]


class _Input(ctypes.Structure):
    _fields_ = [('kind', wintypes.DWORD), ('any', _AnyInput)]


_user32 = ctypes.WinDLL('user32', use_last_error=True)
_user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(_Input), ctypes.c_int]


def _send(key: Key, flags: int) -> None:
    if key is not Key.ESCAPE:
        flags |= _EXTENDED
    scan = _user32.MapVirtualKeyW(key, 0)
    event = _Input(_KEYBOARD, _AnyInput(keyboard=_KeyboardInput(key, scan, flags, 0, 0)))
    if not _user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(event)):
        raise ctypes.WinError(ctypes.get_last_error())


class SendInputKeyboard:
    device_path = 'SendInput'

    def __init__(self) -> None:
        self.presses: list[dict] = []

    def close(self) -> None:
        pass

    def press(self, key: Key) -> None:
        self.presses.append({'at': time.time(), 'press': key.name})
        _send(key, 0)
        time.sleep(_HOLD_S)
        _send(key, _RELEASED)
        time.sleep(_BETWEEN_PRESSES_S)

    def left(self) -> None:
        self.press(Key.LEFT)

    def right(self) -> None:
        self.press(Key.RIGHT)

    def up(self) -> None:
        self.press(Key.UP)

    def down(self) -> None:
        self.press(Key.DOWN)

    def escape(self) -> None:
        self.press(Key.ESCAPE)
