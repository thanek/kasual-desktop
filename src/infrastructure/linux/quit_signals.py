"""Lets Ctrl+C, a kill and a closed terminal quit Kasual Desktop the ordinary way, with everything cleaned up."""

import logging
import signal
import socket

from PyQt6.QtCore import QCoreApplication, QObject, QSocketNotifier, QTimer

logger = logging.getLogger(__name__)

_QUIT_SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
_ENOUGH_FOR_ANY_BURST = 64


class QuitOnSignals(QObject):
    def __init__(self, app: QCoreApplication) -> None:
        super().__init__(app)
        self._app = app
        self._woken, self._wakes_the_event_loop = socket.socketpair()
        self._woken.setblocking(False)
        self._wakes_the_event_loop.setblocking(False)
        signal.set_wakeup_fd(self._wakes_the_event_loop.fileno(), warn_on_full_buffer=False)
        self._notifier = QSocketNotifier(self._woken.fileno(), QSocketNotifier.Type.Read, self)
        self._notifier.activated.connect(self._let_python_run_the_handler)
        for number in _QUIT_SIGNALS:
            signal.signal(number, self._quit)

    def _let_python_run_the_handler(self) -> None:
        self._woken.recv(_ENOUGH_FOR_ANY_BURST)

    def _quit(self, number: int, _frame) -> None:
        logger.info("%s: quitting", signal.Signals(number).name)
        self._let_the_next_signal_kill()
        QTimer.singleShot(0, self._app.quit)

    @staticmethod
    def _let_the_next_signal_kill() -> None:
        for number in _QUIT_SIGNALS:
            signal.signal(number, signal.SIG_DFL)
