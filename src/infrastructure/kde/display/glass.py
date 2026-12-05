"""Frosted panes on KDE: KWin blurs behind the rounded region a window asks for."""

import ctypes
import logging

from PyQt6 import sip
from PyQt6.QtCore import QRectF, QTimer
from PyQt6.QtGui import QPainterPath, QRegion
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.glass import Backdrop, Pane

logger = logging.getLogger(__name__)

_LIBRARY = "libKF6WindowSystem.so.6"
_ENABLE_BLUR_BEHIND = "_ZN14KWindowEffects16enableBlurBehindEP7QWindowbRK7QRegion"
_COMMIT_AFTER_MS = 100


def _bind_blur_behind():
    try:
        function = getattr(ctypes.CDLL(_LIBRARY), _ENABLE_BLUR_BEHIND)
    except (OSError, AttributeError) as exc:
        logger.warning("KWin blur unavailable: %s", exc)
        return None
    function.restype = None
    function.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_void_p]
    return function


def _rounded(pane: Pane) -> QRegion:
    path = QPainterPath()
    path.addRoundedRect(QRectF(pane.rect), pane.radius, pane.radius)
    return QRegion(path.toFillPolygon().toPolygon())


class KWinBackdrop(Backdrop):
    refracts = False

    def __init__(self) -> None:
        self._enable_blur_behind = _bind_blur_behind()

    def prepare(self, window: QWidget) -> None:
        pass

    def frost(self, window: QWidget, panes: tuple[Pane, ...]) -> None:
        handle = window.windowHandle()
        if self._enable_blur_behind is None or handle is None:
            return
        region = QRegion()
        for pane in panes:
            region = region.united(_rounded(pane))
        self._enable_blur_behind(sip.unwrapinstance(handle), bool(panes), sip.unwrapinstance(region))
        # KWindowEffects sends the region after Qt's commit; KWin takes it with the next one.
        QTimer.singleShot(_COMMIT_AFTER_MS, window.repaint)
