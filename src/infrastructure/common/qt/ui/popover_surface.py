"""A popover's own clear window over the screen, so the compositor frosts what lies beneath it."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui import glass
from infrastructure.common.qt.ui.layer_shell import Anchor, Keyboard, Layer
from infrastructure.common.qt.ui.screen_cover import ScreenCover
from infrastructure.common.qt.ui.surface_hiding import SurfaceHiding
from infrastructure.common.qt.ui.top_surface import promote_overlay_surface


class PopoverSurface(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Kasual Overlay")
        self.setStyleSheet("background: transparent;")
        promote_overlay_surface(
            self, layer=Layer.OVERLAY, anchors=Anchor.ALL, exclusive_zone=-1, keyboard=Keyboard.NONE)
        self._hiding = SurfaceHiding(self, Anchor.ALL)
        self._screen_cover = ScreenCover(self, self._hiding)

    def frost(self, card: QWidget, radius: int) -> None:
        glass.frost(self, lambda: [glass.pane_over(card, self, radius)], watched=[card])

    def cover(self) -> None:
        self._screen_cover.cover()
        self.raise_()

    def withdraw(self) -> None:
        self._hiding.hide()
