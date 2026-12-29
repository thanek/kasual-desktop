"""Runs one slow lookup at a time off the GUI thread and hands its answer back on it."""

import logging
import threading
from collections.abc import Callable
from typing import Any

from PyQt6.QtCore import QObject, pyqtSignal

logger = logging.getLogger(__name__)


class BackgroundLookup(QObject):
    _answered = pyqtSignal(object, object)

    def __init__(self) -> None:
        super().__init__()
        self._awaited: Callable[[Any], None] | None = None
        self._answered.connect(self._hand_over)

    @property
    def is_running(self) -> bool:
        return self._awaited is not None

    def start(self, look_up: Callable[[], Any], then: Callable[[Any | None], None]) -> None:
        self._awaited = then
        threading.Thread(target=self._run, args=(look_up, then), daemon=True,
                         name="background-lookup").start()

    def abandon(self) -> None:
        self._awaited = None

    def _run(self, look_up: Callable[[], Any], then: Callable[[Any | None], None]) -> None:
        answer = None
        try:
            answer = look_up()
        except Exception:
            logger.exception("Background lookup failed")
        self._answered.emit(then, answer)

    def _hand_over(self, then: Callable[[Any | None], None], answer: Any | None) -> None:
        if then is self._awaited:
            self._awaited = None
            then(answer)
