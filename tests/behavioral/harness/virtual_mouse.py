import threading
import time

from evdev import AbsInfo, UInput, ecodes as e

NAME = 'behavioral-test-mouse'

_SPAN = 65535
_AXIS = AbsInfo(value=0, min=0, max=_SPAN, fuzz=0, flat=0, resolution=0)
_CAPABILITIES = {
    e.EV_KEY: [e.BTN_LEFT, e.BTN_RIGHT, e.BTN_MIDDLE],
    e.EV_ABS: [(e.ABS_X, _AXIS), (e.ABS_Y, _AXIS)],
}
_JIGGLE_STEP = 64
_JIGGLE_EVERY_S = 0.1


class VirtualMouse:
    def __init__(self) -> None:
        self._ui = UInput(_CAPABILITIES, name=NAME)
        self._x = self._y = _SPAN // 2
        self._jiggling: threading.Event | None = None
        self._jiggler: threading.Thread | None = None
        time.sleep(0.5)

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
        if self._ui is not None:
            self._ui.close()
            self._ui = None

    def _jiggle(self, stop: threading.Event) -> None:
        offset = _JIGGLE_STEP
        while not stop.wait(_JIGGLE_EVERY_S):
            self._move_to(self._x + offset, self._y)
            offset = -offset

    def _move_to(self, x: int, y: int) -> None:
        self._ui.write(e.EV_ABS, e.ABS_X, x)
        self._ui.write(e.EV_ABS, e.ABS_Y, y)
        self._ui.syn()
