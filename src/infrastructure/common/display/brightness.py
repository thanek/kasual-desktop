"""What the brightness adapters of every platform share."""

import logging

from PyQt6.QtCore import QTimer

from domain.system.brightness import Brightness, BrightnessControl

logger = logging.getLogger(__name__)


class DebouncedBrightnessControl(BrightnessControl):
    """Base for adapters with an expensive write: a slider drag emits a tick per
    pixel, and only the last one is worth applying."""

    _DEBOUNCE_MS = 50

    def __init__(self) -> None:
        self._pending: Brightness | None = None
        self._debounce = QTimer()
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(self._DEBOUNCE_MS)
        self._debounce.timeout.connect(self._flush)

    def set(self, brightness: Brightness) -> None:
        self._pending = brightness
        self._debounce.start()

    def _flush(self) -> None:
        brightness, self._pending = self._pending, None
        if brightness is None:
            return
        try:
            self._apply(brightness)
        except Exception as exc:
            logger.error("Error during brightness setting: %s", exc)

    def _apply(self, brightness: Brightness) -> None:
        raise NotImplementedError
