from PyQt6.QtCore import QEvent, QObject, pyqtSignal
from PyQt6.QtGui import QWindow
from PyQt6.QtWidgets import QWidget


class ScreenChange(QObject):
    happened = pyqtSignal()

    def __init__(self, widget: QWidget) -> None:
        super().__init__(widget)
        self._followed: QWindow | None = None
        widget.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Show:
            self._follow(watched.windowHandle())
        return False

    def _follow(self, handle: QWindow | None) -> None:
        if handle is None or handle is self._followed:
            return
        self._followed = handle
        handle.screenChanged.connect(self._announce)

    def _announce(self) -> None:
        self.happened.emit()
