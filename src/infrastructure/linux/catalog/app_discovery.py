"""Detect which system apps are installed — the :class:`AppDiscovery` adapter.

Backs the provisioning catalog's availability filtering and its real-icon
preference. ``shutil.which`` is enough for the system starter apps (Steam,
Heroic) which ship CLI launchers on ``PATH``. A later enhancement could also
scan the XDG ``applications`` dirs (as ``xdg.application_dirs`` does) for
``.desktop`` matches.
"""

import shutil
from collections.abc import Callable
from typing import Any

from domain.provisioning.candidate import CandidateApp
from domain.provisioning.ports import AppDiscovery
from infrastructure.linux.firefox import firefox_cannot_load_the_pad_extension


def _first_in_the_icon_theme(names: tuple[str, ...]) -> str | None:
    from PyQt6.QtGui import QIcon
    return next((name for name in names if name and QIcon.hasThemeIcon(name)), None)


def _right_here(look_up: Callable[[], Any]) -> Any:
    return look_up()


class WhichAppDiscovery(AppDiscovery):
    def __init__(self, on_gui_thread: Callable[[Callable[[], Any]], Any] = _right_here) -> None:
        self._on_gui_thread = on_gui_thread

    def is_available(self, command: str) -> bool:
        return shutil.which(command) is not None

    def runs_the_web_kiosk(self) -> bool:
        return self.is_available("firefox") and not firefox_cannot_load_the_pad_extension()

    def system_icon(self, names: tuple[str, ...]) -> str | None:
        return self._on_gui_thread(lambda: _first_in_the_icon_theme(names))

    def extra_candidates(self) -> list[CandidateApp]:
        return []   # nothing beyond the domain's starter_candidates baseline
