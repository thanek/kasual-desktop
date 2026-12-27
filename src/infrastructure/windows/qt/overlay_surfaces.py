from collections.abc import Callable

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.layer_shell import Anchor, Keyboard, Layer
from infrastructure.common.qt.ui.top_surface import OverlaySurfaces
from infrastructure.windows.qt.foreground_keeper import ForegroundKeeper


class TopmostOverlays(OverlaySurfaces):
    pad_follows_focus = True

    def __init__(self, keeper: ForegroundKeeper, desktop: Callable[[], QWidget | None]) -> None:
        self._keeper = keeper
        self._desktop = desktop

    def lift(self, widget: QWidget, layer: Layer, anchors: Anchor,
             exclusive_zone: int, keyboard: Keyboard) -> None:
        # The window flag rather than raw SetWindowLong, which Qt resets on show.
        widget.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        if keyboard is Keyboard.NONE:
            widget.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self._keep_above_the_desktop(widget)

    def _keep_above_the_desktop(self, widget: QWidget) -> None:
        """Windows raises whichever window it activates, but never above the ones it owns."""
        desktop = self._desktop()
        if desktop is None:
            return
        desktop.winId()
        widget.winId()
        widget.windowHandle().setTransientParent(desktop.windowHandle())

    def take_keyboard(self, widget: QWidget) -> None:
        self._keeper.take(widget)
