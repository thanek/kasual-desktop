"""WindowManager over Sway's i3-IPC CLI (``swaymsg``).

Sway has no minimize concept; minimize maps to moving a window to the
scratchpad, from which ``focus`` pulls it back — a deliberate approximation of
the port's minimize/activate pair.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass

from PyQt6.QtCore import QObject, QTimer

from domain.catalog.window import Window
from infrastructure.wlroots.wm.base import WlrootsWindowManager

_SCRATCHPAD = "__i3_scratch"
_FOLLOW_INTERVAL_MS = 200
_FOLLOW_BUDGET_S = 12.0


def _covers_screen(window: Window) -> bool:
    return window.fullscreen or window.covers_screen


@dataclass(frozen=True)
class _Place:
    workspace: str
    floating:  bool
    in_sight:  bool


class SwayWindowManager(WlrootsWindowManager):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._follow_pids: set[int] = set()
        self._follow_deadline = 0.0
        self._follow_timer = QTimer(self)
        self._follow_timer.setInterval(_FOLLOW_INTERVAL_MS)
        self._follow_timer.timeout.connect(self._do_refresh)
        self._places: dict[str, _Place] = {}
        self._put_away_from: dict[str, _Place] = {}

    def _enum_windows(self) -> list[Window]:
        tree = self._run_json(["swaymsg", "-t", "get_tree"])
        if tree is None:
            return []
        windows: list[Window] = []
        self._places = {}
        self._collect(tree, windows, workspace=None, floating=False)
        return windows

    def _collect(self, node: dict, out: list[Window], workspace: dict | None,
                 floating: bool) -> None:
        if node.get("type") == "workspace":
            workspace = node
        for child in node.get("nodes", []):
            self._collect(child, out, workspace, floating)
        for child in node.get("floating_nodes", []):
            self._collect(child, out, workspace, True)
        place = self._place_in(workspace, floating)
        window = self._to_window(node, place)
        if window is not None:
            out.append(window)
            self._places[window.id] = place

    @staticmethod
    def _place_in(workspace: dict | None, floating: bool) -> _Place:
        if workspace is None:
            return _Place("", floating, in_sight=False)
        name = workspace.get("name") or ""
        on_screen = bool(workspace.get("visible")) and name != _SCRATCHPAD
        return _Place(name, floating, in_sight=on_screen)

    def _to_window(self, node: dict, place: _Place) -> Window | None:
        pid = node.get("pid")
        if not pid or pid == self._our_pid:
            return None
        app_id = node.get("app_id") or (node.get("window_properties") or {}).get("class")
        if not app_id:
            return None
        return Window(
            id=str(node.get("id")),
            title=node.get("name") or "",
            pid=pid,
            active=bool(node.get("focused")),
            # 1 = fullscreen on its output, 2 = across all of them.
            fullscreen=node.get("fullscreen_mode") in (1, 2),
            resource_class=app_id,
            in_sight=place.in_sight,
        )

    def activate_window(self, window_id: str) -> None:
        self._run(["swaymsg", f"[con_id={window_id}] focus"])

    def close_window(self, window_id: str) -> None:
        self._run(["swaymsg", f"[con_id={window_id}] kill"])

    def put_away_window(self, window_id: str) -> None:
        place = self._places.get(window_id)
        if place is not None:
            self._put_away_from[window_id] = place
        self._run(["swaymsg", f"[con_id={window_id}] move scratchpad"])

    def bring_back_window(self, window_id: str) -> None:
        place = self._put_away_from.pop(window_id, None)
        if place is None:
            return
        commands = [f"move container to workspace {json.dumps(place.workspace)}"]
        if not place.floating:
            commands.append("floating disable")
        self._run(["swaymsg", f"[con_id={window_id}] " + ", ".join(commands)])

    def minimize_windows_for_pids(self, pids: set[int]) -> None:
        self._stop_follow()
        for w in self._windows_for_pids(pids):
            self._run(["swaymsg", f"[con_id={w.id}] move scratchpad"])

    def activate_windows_for_pids(self, pids: set[int]) -> None:
        for w in self._windows_for_pids(pids):
            self._run(["swaymsg", f"[con_id={w.id}] focus"])
        self._begin_follow(pids)

    def raise_windows_for_pid_exact(self, pid: int) -> None:
        for w in self._cache.values():
            if w.pid == pid:
                self._run(["swaymsg", f"[con_id={w.id}] focus"])

    def close(self) -> None:
        self._stop_follow()
        super().close()

    # ── launcher focus follow ────────────────────────────────────────────────
    # Sway refuses focus to a window mapped behind a fullscreen one, so a launcher
    # (Witcher 3's REDlauncher behind Steam Big Picture) maps unfocused and every
    # pad press goes to Big Picture. KWin, Mutter and Hyprland focus the new window
    # themselves; Sway does not, so KD keeps chasing the launch's own windows until
    # focus lands inside the app — an explicit focus also drops the fullscreen
    # window, after which Sway focuses whatever maps next on its own.

    def _begin_follow(self, pids: set[int]) -> None:
        self._follow_pids = set(pids)
        self._follow_deadline = time.monotonic() + _FOLLOW_BUDGET_S
        self._follow_timer.start()

    def _stop_follow(self) -> None:
        self._follow_pids = set()
        self._follow_timer.stop()

    def _after_refresh(self) -> None:
        if not self._follow_pids:
            return
        if time.monotonic() >= self._follow_deadline:
            self._stop_follow()
            return
        owned = self._windows_for_pids(self._follow_pids)
        if not any(w.active and _covers_screen(w) for w in owned):
            self._stop_follow()
            return
        target = self._launcher_to_focus(owned)
        if target is not None:
            self._run(["swaymsg", f"[con_id={target.id}] focus"])

    def _launcher_to_focus(self, owned: list[Window]) -> Window | None:
        candidates = [w for w in owned if not w.active and not _covers_screen(w)]
        if not candidates:
            return None
        return max(candidates, key=lambda w: int(w.id))
