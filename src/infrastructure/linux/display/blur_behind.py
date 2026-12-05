"""Frosted panes where the compositor blurs behind the region a window asks for over ext-background-effect (KWin, cosmic-comp)."""

import ctypes
import logging
import os

from PyQt6 import sip
from PyQt6.QtCore import QCoreApplication, QRectF, QTimer
from PyQt6.QtGui import QPainterPath, QRegion
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.glass import Backdrop, Pane

logger = logging.getLogger(__name__)

_LIBRARY = "libKF6WindowSystem.so.6"
_ENABLE_BLUR_BEHIND = "_ZN14KWindowEffects16enableBlurBehindEP7QWindowbRK7QRegion"
_WAYLAND_PLUGIN = os.path.join("kf6", "kwindowsystem", "KF6WindowSystemKWaylandPlugin.so")
_COMMIT_AFTER_MS = 100


def blur_behind_backdrop() -> "BlurBehindBackdrop | None":
    if not _wayland_plugin_installed():
        logger.warning("Blur behind unavailable: KWindowSystem's Wayland plugin is not "
                       "installed (kf6-kwindowsystem)")
        return None
    enable_blur_behind = _bind_blur_behind()
    return BlurBehindBackdrop(enable_blur_behind) if enable_blur_behind else None


def _wayland_plugin_installed() -> bool:
    return any(os.path.exists(os.path.join(directory, _WAYLAND_PLUGIN))
               for directory in QCoreApplication.libraryPaths())


def _bind_blur_behind():
    try:
        function = getattr(ctypes.CDLL(_LIBRARY), _ENABLE_BLUR_BEHIND)
    except (OSError, AttributeError) as exc:
        logger.warning("Blur behind unavailable: %s", exc)
        return None
    function.restype = None
    function.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_void_p]
    return function


def _rounded(pane: Pane) -> QRegion:
    path = QPainterPath()
    path.addRoundedRect(QRectF(pane.rect), pane.radius, pane.radius)
    return QRegion(path.toFillPolygon().toPolygon())


class BlurBehindBackdrop(Backdrop):
    refracts = False

    def __init__(self, enable_blur_behind) -> None:
        self._enable_blur_behind = enable_blur_behind

    def prepare(self, window: QWidget) -> None:
        pass

    def frost(self, window: QWidget, panes: tuple[Pane, ...]) -> None:
        handle = window.windowHandle()
        if handle is None:
            return
        region = QRegion()
        for pane in panes:
            region = region.united(_rounded(pane))
        self._enable_blur_behind(sip.unwrapinstance(handle), bool(panes), sip.unwrapinstance(region))
        # KWindowEffects sends the region after Qt's commit; the compositor takes it with the next one.
        QTimer.singleShot(_COMMIT_AFTER_MS, window.repaint)
