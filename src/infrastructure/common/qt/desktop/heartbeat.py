"""One clock for every status light, ticking only while the Desktop is in front and a light follows it."""

import time
from collections.abc import Callable

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

from infrastructure.common.qt.ui import effects

_FRAME_MS = 33


class Heartbeat(QObject):
    beat = pyqtSignal()

    def __init__(self, seconds: Callable[[], float] = time.monotonic, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.seconds = seconds
        self._playing = False
        self._was_lively = False
        self._ticks = QTimer(self)
        self._ticks.setInterval(_FRAME_MS)
        self._ticks.timeout.connect(self._tick)

    @property
    def ticking(self) -> bool:
        return self._ticks.isActive()

    def follow(self, on_beat: Callable[[], None]) -> None:
        self.beat.connect(on_beat)
        self._tick_only_when_needed()

    def leave(self, on_beat: Callable[[], None]) -> None:
        self.beat.disconnect(on_beat)
        self._tick_only_when_needed()

    def play(self) -> None:
        self._playing = True
        self._tick_only_when_needed()

    def pause(self) -> None:
        self._playing = False
        self._tick_only_when_needed()

    def _tick_only_when_needed(self) -> None:
        needed = self._playing and self.receivers(self.beat) > 0
        if needed and not self.ticking:
            self._ticks.start()
        elif not needed:
            self._ticks.stop()

    def _tick(self) -> None:
        lively = effects.worn().lively
        if lively or self._was_lively:
            self.beat.emit()
        self._was_lively = lively
        self._tick_only_when_needed()
