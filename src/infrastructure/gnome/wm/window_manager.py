"""WindowManager over the Kasual Helper GNOME Shell extension (D-Bus), since Mutter exposes no window list to clients."""

from __future__ import annotations

import json
import logging

from PyQt6.QtCore import QTimer

from domain.catalog.window import Window
from infrastructure.gnome import helper
from infrastructure.linux.wm.base import LinuxPollingWindowManager

logger = logging.getLogger(__name__)

# Mutter ignores activations it dislikes without saying so (see the extension's activationTime).
_FOCUS_READBACK_MS = 400


class GnomeWindowManager(LinuxPollingWindowManager):
    def _enum_windows(self) -> list[Window]:
        raw = helper.list_windows_json()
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
            ))
        return windows

    def activate_window(self, window_id: str) -> None:
        helper.call("ActivateWindow", window_id)

    def close_window(self, window_id: str) -> None:
        helper.call("CloseWindow", window_id)

    def minimize_windows_for_pids(self, pids: set[int]) -> None:
        owned = sorted(self._owned_pids(pids))
        if owned:
            helper.call("MinimizeWindowsForPids", json.dumps(owned))

    def activate_windows_for_pids(self, pids: set[int]) -> None:
        self._activate(pids, list(self._cache.values()), retries=1)

    def _activate(self, pids: set[int], windows: list[Window], retries: int) -> None:
        owned = self._owned_pids(pids)
        wanted = [w.id for w in windows if w.pid in owned]
        for window_id in wanted:
            helper.call("ActivateWindow", window_id)
        if wanted and retries > 0:
            QTimer.singleShot(
                _FOCUS_READBACK_MS, lambda: self._reactivate_unfocused(pids, retries - 1))

    def _reactivate_unfocused(self, pids: set[int], retries: int) -> None:
        windows = self._enum_windows()
        owned = self._owned_pids(pids)
        if any(w.active for w in windows if w.pid in owned):
            return
        logger.warning("Activation ignored for pids %s; asking again", sorted(pids))
        self._activate(pids, windows, retries)

    def raise_windows_for_pid_exact(self, pid: int) -> None:
        for w in self._cache.values():
            if w.pid == pid:
                helper.call("ActivateWindow", w.id)
