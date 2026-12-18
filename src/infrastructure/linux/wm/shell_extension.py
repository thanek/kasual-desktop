"""WindowManager over a Kasual Helper shell extension, for shells that expose no window list to clients."""

from __future__ import annotations

import json
import logging
from typing import Protocol

from PyQt6.QtCore import QTimer

from domain.catalog.window import Window
from infrastructure.linux.wm.base import LinuxPollingWindowManager

logger = logging.getLogger(__name__)

_FOCUS_READBACK_MS = 400


class WindowHelper(Protocol):
    def list_windows_json(self) -> str | None: ...
    def activate_window(self, window_id: str) -> None: ...
    def call(self, method: str, *args) -> object: ...
    def focus_requests_so_far(self) -> int: ...


class ShellExtensionWindowManager(LinuxPollingWindowManager):
    def __init__(self, helper: WindowHelper) -> None:
        super().__init__()
        self._helper = helper

    def _enum_windows(self) -> list[Window]:
        raw = self._helper.list_windows_json()
        if raw is None:
            return []
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            logger.warning("ListWindows JSON error: %s", exc)
            return []
        windows: list[Window] = []
        for entry in data:
            pid = entry.get("pid") or 0
            wm_class = entry.get("wm_class") or ""
            if not wm_class or pid == self._our_pid:
                continue
            windows.append(Window(
                id=str(entry.get("id")),
                title=entry.get("title") or "",
                pid=pid,
                active=bool(entry.get("active")),
                resource_class=wm_class,
                desktop_file=entry.get("desktop_file") or "",
                fullscreen=bool(entry.get("fullscreen")),
                in_sight=entry.get("minimized") is False,
            ))
        return windows

    def activate_window(self, window_id: str) -> None:
        self._helper.activate_window(window_id)

    def put_away_window(self, window_id: str) -> None:
        self._helper.call("MinimizeWindow", window_id)

    def bring_back_window(self, window_id: str) -> None:
        self._helper.call("UnminimizeWindow", window_id)

    def close_window(self, window_id: str) -> None:
        self._helper.call("CloseWindow", window_id)

    def minimize_windows_for_pids(self, pids: set[int]) -> None:
        owned = sorted(self._owned_pids(pids))
        if owned:
            self._helper.call("MinimizeWindowsForPids", json.dumps(owned))

    def activate_windows_for_pids(self, pids: set[int]) -> None:
        self._activate(pids, list(self._cache.values()), retries=1)

    def _activate(self, pids: set[int], windows: list[Window], retries: int) -> None:
        owned = self._owned_pids(pids)
        wanted = [w.id for w in windows if w.pid in owned]
        for window_id in wanted:
            self._helper.activate_window(window_id)
        if wanted and retries > 0:
            request = self._helper.focus_requests_so_far()
            QTimer.singleShot(
                _FOCUS_READBACK_MS,
                lambda: self._reactivate_unfocused(pids, retries - 1, request))

    def _reactivate_unfocused(self, pids: set[int], retries: int, request: int) -> None:
        something_else_asked_for_focus_since = self._helper.focus_requests_so_far() != request
        if something_else_asked_for_focus_since:
            return
        windows = self._enum_windows()
        owned = self._owned_pids(pids)
        if any(w.active for w in windows if w.pid in owned):
            return
        logger.warning("Activation ignored for pids %s; asking again", sorted(pids))
        self._activate(pids, windows, retries)

    def raise_windows_for_pid_exact(self, pid: int) -> None:
        for w in self._cache.values():
            if w.pid == pid:
                self._helper.activate_window(w.id)
