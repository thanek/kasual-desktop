"""Publishes the shell snapshot on the session bus for a test harness, which otherwise drives Kasual Desktop only through the gamepad."""

import logging

from PyQt6.QtCore import QObject, pyqtSlot
from PyQt6.QtDBus import QDBusConnection

from domain.shell.introspection import ShellIntrospection
from domain.system.hud import HudControl
from infrastructure.common.qt.shell_test_api import ShellTestApi
from infrastructure.common.qt.ui.surface_probe import SurfaceProbe
from kasual_kit.kasual_bus import SERVICE

logger = logging.getLogger(__name__)

_PATH = '/Shell'


class ShellIntrospectionService(QObject):
    def __init__(self, shell: ShellIntrospection, hud: HudControl | None = None,
                 parent: QObject | None = None, probe: SurfaceProbe | None = None) -> None:
        super().__init__(parent)
        self._api = ShellTestApi(shell, hud, probe)

        bus = QDBusConnection.sessionBus()
        ok_obj = bus.registerObject(
            _PATH, self, QDBusConnection.RegisterOption.ExportAllSlots,
        )
        ok_svc = bus.registerService(SERVICE)
        if ok_obj and ok_svc:
            logger.info('Test API published (%s %s)', SERVICE, _PATH)
        else:
            logger.warning(
                'Test API unavailable: registerObject=%s registerService=%s',
                ok_obj, ok_svc,
            )

    @pyqtSlot(result=str)
    def Snapshot(self) -> str:
        return self._api.snapshot()

    @pyqtSlot(bool, result=str)
    def FloodSurfaces(self, flooded: bool) -> str:
        return self._api.flood_surfaces(flooded)
