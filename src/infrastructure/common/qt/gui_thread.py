"""Asks Qt, from any thread, what only the GUI thread may look up."""

import threading
from collections.abc import Callable
from typing import Any

from PyQt6.QtCore import QObject, Qt, pyqtSignal


class GuiThread(QObject):
    _asked = pyqtSignal(object)

    def __init__(self) -> None:
        super().__init__()
        self._asked.connect(self._answer, Qt.ConnectionType.BlockingQueuedConnection)

    def call(self, look_up: Callable[[], Any]) -> Any:
        if threading.current_thread() is threading.main_thread():
            return look_up()
        answers: list[Any] = []
        self._asked.emit(lambda: answers.append(look_up()))
        application_quit_before_answering = not answers
        return None if application_quit_before_answering else answers[0]

    def _answer(self, answer: Callable[[], None]) -> None:
        answer()
