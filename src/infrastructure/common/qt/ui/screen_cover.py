"""A clear top-level surface stretched over the whole target screen."""

from PyQt6.QtCore import QEvent, QObject, QSize, QTimer
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui import top_surface
from infrastructure.common.qt.ui.click_catcher import ClickCatcher
from infrastructure.common.qt.ui.screen_change import ScreenChange
from infrastructure.common.qt.ui.surface_hiding import SurfaceHiding
from infrastructure.common.qt.ui.target_screen import target_size_at_scale


class ScreenCover(QObject):
    def __init__(self, window: QWidget, hiding: SurfaceHiding) -> None:
        super().__init__(window)
        self._window = window
        self._hiding = hiding
        ScreenChange(window).happened.connect(self._fill_soon)
        window.installEventFilter(self)
        if top_surface.in_use().clicks_fall_through_clear_areas:
            ClickCatcher(window)

    def cover(self) -> None:
        """Fill the screen, staying an ordinary window where fullscreen would cost
        the window its alpha."""
        self._hiding.unhide()
        if not top_surface.in_use().fullscreen_loses_translucency:
            self._window.showFullScreen()
            return
        self._fill_target_screen()
        self._window.show()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Resize and self._smaller_than_target_screen():
            self._fill_soon()
        return False

    def _fill_soon(self) -> None:
        if top_surface.in_use().fullscreen_loses_translucency:
            QTimer.singleShot(0, self._fill_target_screen)

    def _smaller_than_target_screen(self) -> bool:
        size = self._covering_size()
        return size is not None and (
            self._window.width() < size.width() or self._window.height() < size.height())

    def _covering_size(self) -> QSize | None:
        return target_size_at_scale(self._window.devicePixelRatioF())

    def _fill_target_screen(self) -> None:
        size = self._covering_size()
        if size is not None:
            # Fixed, or Mutter maximizes a screen-filling window into the work area
            # and a maximized window is denied the layer that keeps it above the
            # fullscreen Desktop.
            self._window.setFixedSize(size)
            self._window.resize(size)
