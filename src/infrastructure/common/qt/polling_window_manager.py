"""Cache, refresh and event plumbing shared by WindowManagers built on whole-list snapshots."""

from __future__ import annotations

import logging
import os

from collections.abc import Callable

from PyQt6.QtCore import QObject, QTimer

from domain.catalog.window import Window
from domain.lifecycle.window_manager import WindowManager
from domain.shared.event_emitter import EventEmitter, Unsubscribe
from infrastructure.common.qt._meta import ProtocolQtMeta

logger = logging.getLogger(__name__)


class PollingWindowManager(QObject, WindowManager, metaclass=ProtocolQtMeta):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._windows_emitter: EventEmitter[list[Window]] = EventEmitter()
        self._cache: dict[str, Window] = {}
        self._active_window_id: str | None = None
        self._our_pid = os.getpid()
        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self._do_refresh)
        self._refresh_pending = False

    def start_periodic_refresh(self, interval_ms: int = 3000) -> None:
        self._request_list_refresh()
        self._refresh_timer.start(interval_ms)

    def stop_refresh(self) -> None:
        self._refresh_timer.stop()

    def refresh_now(self) -> None:
        self._request_list_refresh()

    def bring_cache_up_to_date(self) -> None:
        self._do_refresh()

    def _request_list_refresh(self) -> None:
        if self._refresh_pending:
            return
        self._refresh_pending = True
        QTimer.singleShot(0, self._do_refresh)

    def _do_refresh(self) -> None:
        self._refresh_pending = False
        windows = [self._identified(window) for window in self._enum_windows()]
        self._cache = {w.id: w for w in windows}
        self._active_window_id = next((w.id for w in windows if w.active), None)
        self._windows_emitter.emit(windows)
        self._after_refresh()
        logger.debug("Windows list: %d, active: %s", len(self._cache), self._active_window_id)

    def _identified(self, window: Window) -> Window:
        return window

    def _after_refresh(self) -> None:
        pass

    def get_active_window_id(self) -> str | None:
        return self._active_window_id

    def get_cached_title(self, window_id: str) -> str | None:
        w = self._cache.get(window_id)
        return w.title if w else None

    def window_exists(self, window_id: str) -> bool:
        return window_id in self._cache

    def cached_windows(self) -> list[Window]:
        return list(self._cache.values())

    def on_windows_updated(
        self, handler: Callable[[list[Window]], None]
    ) -> Unsubscribe:
        return self._windows_emitter.subscribe(handler)

    def close(self) -> None:
        self.stop_refresh()

    def _windows_for_pids(self, pids: set[int]) -> list[Window]:
        owned = self._owned_pids(pids)
        return [w for w in self._cache.values() if w.pid in owned]

    def _owned_pids(self, pids: set[int]) -> set[int]:
        raise NotImplementedError

    def _enum_windows(self) -> list[Window]:
        raise NotImplementedError
