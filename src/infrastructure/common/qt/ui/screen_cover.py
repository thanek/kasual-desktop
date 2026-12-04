"""A clear top-level surface stretched over the whole target screen."""

from PyQt6.QtCore import QEvent, QObject, QTimer
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.surface_hiding import SurfaceHiding
from infrastructure.common.qt.ui.target_screen import narrower_than_target_screen, target_screen
from infrastructure.common.qt.ui.top_surface import fullscreen_loses_translucency


class ScreenCover(QObject):
    def __init__(self, window: QWidget, hiding: SurfaceHiding) -> None:
        super().__init__(window)
        self._window = window
        self._hiding = hiding
        window.installEventFilter(self)

    def cover(self) -> None:
        """Fill the screen, staying an ordinary window where fullscreen would cost
        the window its alpha."""
        self._hiding.unhide()
        if not fullscreen_loses_translucency():
            self._window.showFullScreen()
            return
        self._fill_target_screen()
        self._window.show()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (event.type() == QEvent.Type.Resize and fullscreen_loses_translucency()
                and narrower_than_target_screen(self._window)):
            QTimer.singleShot(0, self._fill_target_screen)
        return False

    def _fill_target_screen(self) -> None:
        screen = target_screen()
        if screen is not None:
            # Fixed, or Mutter maximizes a screen-filling window into the work area
            # and a maximized window is denied the layer that keeps it above the
            # fullscreen Desktop.
            self._window.setFixedSize(screen.geometry().size())
            self._window.resize(screen.geometry().size())
