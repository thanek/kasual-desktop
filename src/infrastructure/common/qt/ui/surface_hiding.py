"""How a top-level's hide reaches its Wayland surface.

Mutter: a surface remapped within Qt's 100 ms frame-callback timeout comes up
blank, and the chrome hides and re-shows in one event-loop turn — so the unmap
waits, and a show cancels it. Measured: 100 ms blank, 200 ms renders.

cosmic-comp drops the connection on an unmap, and Muffin refuses the layer role
again to a surface that once had it, so there the surface is parked off-screen
instead and never unmapped — nor, therefore, deleted.
"""

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui import top_surface
from infrastructure.common.qt.ui.layer_shell import Anchor

UNMAP_DELAY_MS = 150

# Retired parked widgets, held for the process's lifetime: dropping the last
# reference deletes the widget, and deleting tears the surface down.
_kept_alive: list[QWidget] = []


class SurfaceHiding:
    """Turns a widget's ``hide()`` into whatever this compositor survives."""

    def __init__(self, widget: QWidget, anchors: Anchor = Anchor.ALL) -> None:
        self._widget = widget
        surfaces = top_surface.in_use()
        self._deferred = surfaces.unmap_waits_for_frame_callback
        self._parked = surfaces.parking(widget, anchors)
        self._hidden = False
        self._timer = QTimer(widget)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._unmap)

    @property
    def is_hidden(self) -> bool:
        """Whether the last call was a hide. Parked and deferred surfaces stay
        mapped, so Qt's own answer disagrees."""
        return self._hidden

    def hide(self) -> None:
        self._hidden = True
        if self._parked is not None:
            self._parked.park()
        elif not self._deferred:
            self._unmap()
        elif self._widget.isVisible():
            self._timer.start(UNMAP_DELAY_MS)

    def unhide(self) -> None:
        """Undo the hide, whichever form it took. Called as the show begins."""
        self._hidden = False
        self._timer.stop()
        if self._parked is not None:
            self._parked.unpark()

    def retire(self) -> None:
        """Leave the screen for good and give the widget up: deleted, or kept forever
        where deleting would tear its surface down. One never mapped has no surface."""
        mapped = self._widget.isVisible()
        self.hide()
        if self._parked is not None and mapped:
            _kept_alive.append(self._widget)
        else:
            self._widget.deleteLater()

    def _unmap(self) -> None:
        QWidget.hide(self._widget)
