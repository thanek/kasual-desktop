"""PointerSource for Windows: desktop duplication says whether the system draws the pointer.

GetCursorInfo will not do: it calls a pointer hidden by the magnifier's switch a visible one.
"""

import ctypes
import os
import time
import uuid
from ctypes import wintypes

from tests.behavioral.harness.screen_capture import build_screen_capture
from tests.behavioral.harness.sources.screen_captures import WHERE_THE_POINTER_STANDS

_HARDWARE_DRIVER = 1
_BGRA_SUPPORT = 0x20
_SDK_VERSION = 7
_DXGI_DEVICE = '54ec77fa-1377-44e6-8c32-88fd5f44c84c'
_DXGI_OUTPUT_1 = '00cddea8-939b-4b83-a340-a685226666cc'

_QUERY_INTERFACE = 0
_RELEASE = 2
_DEVICE_GET_ADAPTER = 7
_ADAPTER_ENUM_OUTPUTS = 7
_OUTPUT_DUPLICATE = 22
_DUPLICATION_ACQUIRE_FRAME = 8
_DUPLICATION_RELEASE_FRAME = 14

_NO_NEW_FRAME = 0x887A0027
_FRAME_WAIT_MS = 50
_WATCH_S = 0.3
_SETTLE_S = 0.5


class _FrameInfo(ctypes.Structure):
    _fields_ = [
        ('last_present', ctypes.c_int64), ('last_mouse_update', ctypes.c_int64),
        ('accumulated_frames', wintypes.UINT), ('rects_coalesced', wintypes.BOOL),
        ('protected_masked', wintypes.BOOL), ('pointer_x', wintypes.LONG),
        ('pointer_y', wintypes.LONG), ('pointer_visible', wintypes.BOOL),
        ('metadata_size', wintypes.UINT), ('pointer_shape_size', wintypes.UINT),
    ]


def _call(com_object: ctypes.c_void_p, method: int, *args, types: tuple = ()) -> int:
    methods = ctypes.cast(com_object, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    prototype = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *types)
    return prototype(methods[method])(com_object, *args) & 0xFFFFFFFF


def _checked(result: int) -> None:
    if result & 0x80000000:
        raise OSError(f'desktop duplication failed: 0x{result:08x}')


def _obtain(com_object: ctypes.c_void_p, method: int, *args, types: tuple = ()) -> ctypes.c_void_p:
    found = ctypes.c_void_p()
    _checked(_call(com_object, method, *args, ctypes.byref(found), types=(*types, ctypes.c_void_p)))
    return found


def _as_interface(com_object: ctypes.c_void_p, interface: str) -> ctypes.c_void_p:
    interface_id = (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(interface).bytes_le)
    return _obtain(com_object, _QUERY_INTERFACE, interface_id, types=(ctypes.c_void_p,))


def _duplicate_the_primary_screen() -> ctypes.c_void_p:
    device = ctypes.c_void_p()
    _checked(ctypes.windll.d3d11.D3D11CreateDevice(
        None, _HARDWARE_DRIVER, None, _BGRA_SUPPORT, None, 0, _SDK_VERSION,
        ctypes.byref(device), None, None) & 0xFFFFFFFF)
    adapter = _obtain(_as_interface(device, _DXGI_DEVICE), _DEVICE_GET_ADAPTER)
    screen = _obtain(adapter, _ADAPTER_ENUM_OUTPUTS, 0, types=(wintypes.UINT,))
    return _obtain(_as_interface(screen, _DXGI_OUTPUT_1), _OUTPUT_DUPLICATE, device,
                   types=(ctypes.c_void_p,))


class DuplicatedPointerSource:
    def __init__(self) -> None:
        self._duplication: ctypes.c_void_p | None = None
        self._visible: bool | None = None

    def is_available(self) -> bool:
        try:
            _call(_duplicate_the_primary_screen(), _RELEASE)
        except OSError:
            return False
        return True

    def state(self) -> str:
        return f'desktop duplication last saw the pointer {"drawn" if self._visible else "not drawn"}'

    def place(self, mouse) -> None:
        self._watch(_FRAME_WAIT_MS / 1000)
        mouse.place(*WHERE_THE_POINTER_STANDS)
        self._watch(_SETTLE_S)

    def drawn(self) -> bool | None:
        self._watch(_WATCH_S)
        return self._visible

    def keep_evidence(self, kept: str) -> None:
        build_screen_capture()(os.path.join(kept, 'screen.png'))

    def discard(self) -> None:
        if self._duplication is not None:
            _call(self._duplication, _RELEASE)
            self._duplication = None

    def _watch(self, seconds: float) -> None:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self._take_frame()

    def _take_frame(self) -> None:
        if self._duplication is None:
            self._duplication = _duplicate_the_primary_screen()
        frame, picture = _FrameInfo(), ctypes.c_void_p()
        result = _call(self._duplication, _DUPLICATION_ACQUIRE_FRAME, _FRAME_WAIT_MS,
                       ctypes.byref(frame), ctypes.byref(picture),
                       types=(wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p))
        if result == _NO_NEW_FRAME:
            return
        if result & 0x80000000:
            self.discard()
            return
        if picture:
            _call(picture, _RELEASE)
        _call(self._duplication, _DUPLICATION_RELEASE_FRAME)
        if frame.last_mouse_update:
            self._visible = bool(frame.pointer_visible)
