"""When the screensaver is held off and when it is poked, whatever the system's own calls are."""

import logging
import time
from collections.abc import Callable
from typing import Protocol

from PyQt6.QtCore import QEvent, QObject
from PyQt6.QtWidgets import QWidget

logger = logging.getLogger(__name__)

# KDE's shortest idle timeout (dim / autolock) is one minute.
THROTTLE_SECONDS = 30.0


class ScreenSaverHold(Protocol):
    def inhibit(self) -> None: ...

    def release(self) -> None: ...


class ScreenSaverWaker:
    """Rate-limited user-activity poke. GUI-thread only."""

    def __init__(self, send: Callable[[], None]) -> None:
        self._send = send
        self._last_poke: float | None = None

    def poke(self) -> None:
        now = time.monotonic()
        if self._last_poke is not None and now - self._last_poke < THROTTLE_SECONDS:
            return
        self._last_poke = now
        logger.debug("Gamepad activity — waking the screensaver")
        self._send()


class VisibilityInhibitor(QObject):
    """Keeps the inhibition exactly while the watched top-level widget is shown."""

    def __init__(self, inhibitor: ScreenSaverHold, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._inhibitor = inhibitor

    def watch(self, widget: QWidget) -> None:
        widget.installEventFilter(self)

    def eventFilter(self, obj, event) -> bool:
        if event.type() == QEvent.Type.Show:
            self._inhibitor.inhibit()
        elif event.type() == QEvent.Type.Hide:
            self._inhibitor.release()
        return False
