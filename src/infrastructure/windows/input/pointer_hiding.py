"""PointerHiding for Windows: the magnifier's switch for the system pointer, which reaches
every application's windows. Windows brings the pointer back itself if this process dies."""

import ctypes
import logging
from typing import Protocol

from PyQt6.QtCore import QObject

from domain.input.pointer_hiding import PointerHiding
from infrastructure.common.qt.pointer_idleness import PointerIdleness

logger = logging.getLogger(__name__)


class SystemPointer(Protocol):
    def show(self, visible: bool) -> bool: ...


class MagnifierSystemPointer(SystemPointer):
    def __init__(self) -> None:
        self._magnification = ctypes.WinDLL("Magnification")
        self._initialized = bool(self._magnification.MagInitialize())

    def show(self, visible: bool) -> bool:
        return self._initialized and bool(self._magnification.MagShowSystemCursor(visible))


class WindowsPointerHiding(PointerHiding):
    def __init__(self, parent: QObject | None = None, pointer: SystemPointer | None = None) -> None:
        self._pointer = pointer or MagnifierSystemPointer()
        self._idleness = PointerIdleness(parent, on_rest=self._hide, on_move=self._show)
        self._hiding = False

    def hide_while_idle(self) -> None:
        if self._hiding:
            return
        self._hiding = True
        self._idleness.start()

    def keep_visible(self) -> None:
        if not self._hiding:
            return
        self._hiding = False
        self._idleness.stop()
        self._show()

    def _hide(self) -> None:
        if not self._pointer.show(False):
            logger.warning("Windows refused to hide the pointer; it stays on screen")

    def _show(self) -> None:
        self._pointer.show(True)
