"""Detect which system apps are installed — the :class:`AppDiscovery` adapter.

Backs the provisioning catalog's availability filtering and its real-icon
preference. ``shutil.which`` is enough for the system starter apps (Steam,
Heroic) which ship CLI launchers on ``PATH``. A later enhancement could also
scan the XDG ``applications`` dirs (as ``window_icons._xdg_app_dirs`` does) for
``.desktop`` matches.
"""

import shutil

from domain.provisioning.candidate import CandidateApp
from domain.provisioning.ports import AppDiscovery
from infrastructure.linux.firefox import firefox_cannot_load_the_pad_extension


class WhichAppDiscovery(AppDiscovery):
    def is_available(self, command: str) -> bool:
        return shutil.which(command) is not None

    def runs_the_web_kiosk(self) -> bool:
        return self.is_available("firefox") and not firefox_cannot_load_the_pad_extension()

    def system_icon(self, names: tuple[str, ...]) -> str | None:
        # Qt is imported lazily: provisioning runs after the QApplication exists
        # (see main.py), but this module is otherwise import-time Qt-free.
        from PyQt6.QtGui import QIcon

        for name in names:
            if name and QIcon.hasThemeIcon(name):
                return name
        return None

    def extra_candidates(self) -> list[CandidateApp]:
        return []   # nothing beyond the domain's starter_candidates baseline
