"""Publishes the shell snapshot on the session bus for a test harness, which otherwise drives Kasual Desktop only through the gamepad."""

import json
import logging

from dataclasses import asdict

from PyQt6.QtCore import QObject, pyqtSlot
from PyQt6.QtDBus import QDBusConnection

from domain.shell.introspection import ShellIntrospection
from domain.system.hud import HudControl
from infrastructure.common.qt.ui.surface_probe import SurfaceProbe
from kasual_kit.kasual_bus import SERVICE

logger = logging.getLogger(__name__)

_PATH = '/Shell'


class ShellIntrospectionService(QObject):
    def __init__(self, shell: ShellIntrospection, hud: HudControl | None = None,
                 parent: QObject | None = None, probe: SurfaceProbe | None = None) -> None:
        super().__init__(parent)
        self._shell = shell
        self._hud = hud
        self._probe = probe or SurfaceProbe()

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
        state = asdict(self._shell.snapshot())
        state['hud'] = {
            'available': self._hud is not None and self._hud.is_available(),
            'level': self._hud.level().value if self._hud is not None else None,
        }
        return json.dumps(state)

    @pyqtSlot(bool, result=str)
    def FloodSurfaces(self, flooded: bool) -> str:
        if not flooded:
            self._probe.recede()
            return '{}'
        return json.dumps(self._probe.flood())
