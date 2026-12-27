"""What a test harness may ask the running shell, whichever transport carries the question."""

import json
from dataclasses import asdict

from domain.shell.introspection import ShellIntrospection
from domain.system.hud import HudControl
from infrastructure.common.qt.ui.surface_probe import SurfaceProbe


class ShellTestApi:
    def __init__(self, shell: ShellIntrospection, hud: HudControl | None = None,
                 probe: SurfaceProbe | None = None) -> None:
        self._shell = shell
        self._hud = hud
        self._probe = probe or SurfaceProbe()

    def snapshot(self) -> str:
        state = asdict(self._shell.snapshot())
        state['hud'] = {
            'available': self._hud is not None and self._hud.is_available(),
            'level': self._hud.level().value if self._hud is not None else None,
        }
        return json.dumps(state)

    def flood_surfaces(self, flooded: bool) -> str:
        if not flooded:
            self._probe.recede()
            return '{}'
        return json.dumps(self._probe.flood())
