from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.layer_shell import Anchor, Keyboard, Layer
from infrastructure.common.qt.ui.top_surface import OverlaySurfaces


class TopmostOverlays(OverlaySurfaces):
    def lift(self, widget: QWidget, layer: Layer, anchors: Anchor,
             exclusive_zone: int, keyboard: Keyboard) -> None:
        # The window flag rather than raw SetWindowLong, which Qt resets on show.
        widget.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
