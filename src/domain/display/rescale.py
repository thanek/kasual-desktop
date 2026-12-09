"""Kasual Desktop redraws at a new scale once a screen changes its resolution, but never under
a running app: the restart waits until the last one ends."""

from collections.abc import Callable

from domain.display.relaunch import AnnouncedRelaunch
from domain.lifecycle.process_manager import ProcessManager


class RescaleWhenIdle:
    def __init__(self, scale_is_stale: Callable[[], bool], apps: ProcessManager,
                 relaunch: AnnouncedRelaunch) -> None:
        self._scale_is_stale = scale_is_stale
        self._apps = apps
        self._relaunch = relaunch
        self._relaunching = False
        apps.on_finished(lambda _finished: self.rescale_if_needed())

    def rescale_if_needed(self) -> None:
        if self._relaunching or self._apps.is_running() or not self._scale_is_stale():
            return
        self._relaunching = True
        self._relaunch.relaunch_to_fit_the_screen()
