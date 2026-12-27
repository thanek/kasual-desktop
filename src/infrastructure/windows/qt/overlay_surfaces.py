from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.layer_shell import Anchor, Keyboard, Layer
from infrastructure.common.qt.ui.top_surface import OverlaySurfaces
from infrastructure.windows.qt.foreground_keeper import ForegroundKeeper


class TopmostOverlays(OverlaySurfaces):
    pad_follows_focus = True

    def __init__(self, keeper: ForegroundKeeper) -> None:
        self._keeper = keeper

    def lift(self, widget: QWidget, layer: Layer, anchors: Anchor,
             exclusive_zone: int, keyboard: Keyboard) -> None:
        # The window flag rather than raw SetWindowLong, which Qt resets on show.
        widget.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)

    def take_keyboard(self, widget: QWidget) -> None:
        self._keeper.take(widget)
