"""Moves the real pointer of the primary screen, as an absolute mouse would."""

import ctypes
import threading

_MOVE = 0x0001
_ABSOLUTE = 0x8000
_SPAN = 65535
_JIGGLE_STEP = 64
_JIGGLE_EVERY_S = 0.1


class WindowsMouse:
    def __init__(self) -> None:
        self._x = self._y = _SPAN // 2
        self._jiggling: threading.Event | None = None
        self._jiggler: threading.Thread | None = None

    def place(self, x_fraction: float, y_fraction: float) -> None:
        self._x, self._y = round(x_fraction * _SPAN), round(y_fraction * _SPAN)
        self._move_to(self._x, self._y)

    def start_jiggling(self) -> None:
        self._jiggling = threading.Event()
        self._jiggler = threading.Thread(target=self._jiggle, args=(self._jiggling,), daemon=True)
        self._jiggler.start()

    def stop_jiggling(self) -> None:
        if self._jiggling is None:
            return
        self._jiggling.set()
        self._jiggler.join()
        self._jiggling = self._jiggler = None
        self._move_to(self._x, self._y)

    def close(self) -> None:
        self.stop_jiggling()

    def _jiggle(self, stop: threading.Event) -> None:
        offset = _JIGGLE_STEP
        while not stop.wait(_JIGGLE_EVERY_S):
            self._move_to(self._x + offset, self._y)
            offset = -offset

    @staticmethod
    def _move_to(x: int, y: int) -> None:
        ctypes.windll.user32.mouse_event(_MOVE | _ABSOLUTE, x, y, 0, 0)
