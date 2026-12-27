"""A picture held over the whole screen while Kasual Desktop restarts behind it, faded away once the new one is drawn."""

from dataclasses import dataclass

from PyQt6.QtCore import QTimer, QVariantAnimation, Qt, pyqtSignal
from PyQt6.QtGui import QPainter, QPaintEvent, QPixmap
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.layer_shell import Keyboard
from infrastructure.common.qt.ui.top_surface import promote_overlay_surface

_ON_THE_SCREEN_AFTER_FIRST_PAINT_MS = 50
_FADE_MS = 250
_TITLE = "Kasual Desktop Curtain"


@dataclass(frozen=True)
class StillFrame:
    picture: QPixmap
    screen_name: str


class CurtainWindow(QWidget):
    shown = pyqtSignal()
    lifted = pyqtSignal()

    def __init__(self, picture: QPixmap) -> None:
        super().__init__()
        self._picture = picture
        self._opacity = 1.0
        self._painted_once = False
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle(_TITLE)
        promote_overlay_surface(self, keyboard=Keyboard.NONE)
        self._fade = QVariantAnimation(self, startValue=1.0, endValue=0.0, duration=_FADE_MS)
        self._fade.valueChanged.connect(self._fade_to)
        self._fade.finished.connect(self.lifted)

    def hold(self) -> None:
        # Fullscreen, or GNOME keeps its top panel and dock over the curtain.
        self.showFullScreen()

    def lift(self) -> None:
        if self._fade.state() != QVariantAnimation.State.Running:
            self._fade.start()

    def _fade_to(self, opacity: float) -> None:
        self._opacity = opacity
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setOpacity(self._opacity)
        if self._picture.isNull():
            painter.fillRect(self.rect(), Qt.GlobalColor.black)
        else:
            painter.drawPixmap(self.rect(), self._picture)
        painter.end()
        if not self._painted_once:
            self._painted_once = True
            QTimer.singleShot(_ON_THE_SCREEN_AFTER_FIRST_PAINT_MS, self.shown)
