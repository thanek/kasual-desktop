"""Overlays on Wayland: on wlr-layer-shell where the session offers it, ordinary windows elsewhere."""

from PyQt6.QtCore import QCoreApplication, QSize
from PyQt6.QtGui import QHideEvent, QShowEvent
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.layer_shell import Anchor, Keyboard, Layer
from infrastructure.common.qt.ui.top_surface import OverlaySurfaces, Parking
from infrastructure.linux.wayland import layer_shell


class CornerPixel(Parking):
    """A layer surface shrunk to a corner pixel instead of unmapped: off the screen
    with nothing torn down. Qt still calls the widget visible, so the map-state
    events its onlookers filter for are sent by hand."""

    def __init__(self, widget: QWidget, anchors: Anchor) -> None:
        self._widget = widget
        self._anchors = anchors
        self._size_before_parking: QSize | None = None

    @property
    def _is_parked(self) -> bool:
        return self._size_before_parking is not None

    def park(self) -> None:
        if self._is_parked:
            return
        self._size_before_parking = self._widget.size()
        layer_shell.set_anchors(self._widget, Anchor.TOP | Anchor.LEFT)
        layer_shell.set_size(self._widget, 1, 1)
        self._commit_with_the_next_frame()
        QCoreApplication.sendEvent(self._widget, QHideEvent())

    def unpark(self) -> None:
        if not self._is_parked:
            return
        # The compositor sizes an anchored surface, so only this undoes the park.
        self._widget.resize(self._size_before_parking)
        self._size_before_parking = None
        layer_shell.set_size(self._widget, 0, 0)
        layer_shell.set_anchors(self._widget, self._anchors)
        self._commit_with_the_next_frame()
        QCoreApplication.sendEvent(self._widget, QShowEvent())

    def _commit_with_the_next_frame(self) -> None:
        self._widget.update()


class _WaylandOverlays(OverlaySurfaces):
    def lift(self, widget: QWidget, layer: Layer, anchors: Anchor,
             exclusive_zone: int, keyboard: Keyboard) -> None:
        layer_shell.make_layer_surface(widget, layer=layer, anchors=anchors,
                                       exclusive_zone=exclusive_zone, keyboard=keyboard)


class OrdinaryOverlays(_WaylandOverlays):
    fullscreen_loses_translucency = True
    unmap_waits_for_frame_callback = True


class LayerShellOverlays(_WaylandOverlays):
    sized_by_compositor = True

    def __init__(self, stay_mapped: bool) -> None:
        self._stay_mapped = stay_mapped

    def take_keyboard(self, widget: QWidget) -> None:
        self._ask_for_keyboard(widget, Keyboard.EXCLUSIVE)

    def give_up_keyboard(self, widget: QWidget) -> None:
        self._ask_for_keyboard(widget, Keyboard.NONE)

    @staticmethod
    def _ask_for_keyboard(widget: QWidget, keyboard: Keyboard) -> None:
        layer_shell.set_keyboard(widget, keyboard)
        widget.update()

    def parking(self, widget: QWidget, anchors: Anchor) -> Parking | None:
        return CornerPixel(widget, anchors) if self._stay_mapped else None
