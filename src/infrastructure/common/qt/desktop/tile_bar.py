"""The favorites row: pinned apps, the [＋] tile, games launched from a library, then open windows."""

import logging
import os
import time
from collections.abc import Callable, Sequence

from PyQt6.QtCore import Qt, QTimer, QEasingCurve, QPropertyAnimation, pyqtSignal
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QScrollArea

from domain.catalog.app import App
from domain.catalog.app_status import AppStatus, StartingApps
from domain.catalog.launch_watch import LaunchWatch
from domain.catalog.live_catalog import LiveCatalog
from domain.catalog.target import AddTileTarget, AppTarget, Target, target_at_index
from domain.catalog.window import Window
from domain.catalog.window_rules import (
    ProcessTree, belongs_to_app, external_windows, is_app_running, resolve_recall_trigger,
)
from domain.input.vocabulary import TileTrigger
from domain.lifecycle.process_manager import ProcessManager
from domain.shell.introspection import TILE_ADD, TILE_APP, TILE_WINDOW
from domain.shared.text import truncate
from infrastructure.common.qt._meta import ProtocolQtMeta
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.effects.focus_trail import FocusTrail
from infrastructure.common.qt.ui.hover import ParkedCursorGate
from infrastructure.common.qt.ui.target_screen import target_screen
from infrastructure.common.qt.ui.scenery import Scenery
from domain.lifecycle.tile_bar_view import TileBarView
from domain.navigation.bar_views import TileFocusView, TileReorderView
from domain.provisioning.game_origin import launcher_of
from .app_tile import AddTile, AppTile, TILE_H, TILE_SEL_H, tile_for_app
from .heartbeat import Heartbeat
from .tile_ground import TileGround
from .window_icons import WindowIconResolver

logger = logging.getLogger(__name__)

_DYN_TILE_MAX_TITLE = 22
_SCROLL_ANIM_MS     = 220
_LAUNCH_PATIENCE_MS = 150_000


def _monotonic_ms() -> float:
    return time.monotonic() * 1000


class TileBar(QScrollArea, TileBarView, TileFocusView, TileReorderView, metaclass=ProtocolQtMeta):
    activated         = pyqtSignal(object)
    add_requested     = pyqtSignal()
    add_abandoned     = pyqtSignal()
    windows_changed   = pyqtSignal()
    tile_hovered      = pyqtSignal(int)
    tile_context_menu = pyqtSignal()
    focus_changed     = pyqtSignal(bool)

    def __init__(self, apps: LiveCatalog, app_manager: ProcessManager,
                 processes: ProcessTree = ProcessTree(),
                 scenery: Scenery | None = None,
                 hover_gate: ParkedCursorGate | None = None,
                 trail: FocusTrail | None = None,
                 heartbeat: Heartbeat | None = None,
                 on_launch_ended: Callable[[str], None] = lambda _app_id: None,
                 clock_ms: Callable[[], float] = _monotonic_ms,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._apps          = apps
        self._scenery       = scenery
        self._app_manager   = app_manager
        self._icon_resolver = WindowIconResolver()
        self._processes     = processes
        self._hover_gate    = hover_gate or ParkedCursorGate()
        self._trail         = trail or FocusTrail()
        self._heartbeat     = heartbeat or Heartbeat()
        self._on_launch_ended = on_launch_ended
        self._clock_ms      = clock_ms
        self._launches      = LaunchWatch(_LAUNCH_PATIENCE_MS)
        self._starting      = StartingApps(_LAUNCH_PATIENCE_MS)

        self._tile_index = 0
        self._focused    = True
        self._scroll_anim: QPropertyAnimation | None = None

        self._dynamic_tiles: list[tuple[str, str, AppTile]] = []
        self._pinned_window_ids: set[str]                   = set()
        self._dynamic_pids:  dict[str, int]                 = {}
        self._last_windows:  list[Window]                   = []
        self._dyn_signature: tuple | None                   = None
        self._dyn_order: list[str]                          = []

        self.setFixedHeight(TILE_SEL_H + 100)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        container = TileGround()
        container.setStyleSheet("background: transparent;")
        self._tile_layout = QHBoxLayout(container)
        screen_half = target_screen().size().width() // 2
        self._tile_layout.setContentsMargins(screen_half, 50, screen_half, 50)
        self._tile_layout.setSpacing(24)

        self._tiles: list[AppTile] = []
        for app in self._apps:
            tile = self._make_static_tile(app)
            self._tile_layout.addWidget(tile)
            self._tiles.append(tile)

        self._add_tile = AddTile()
        self._add_tile.clicked.connect(self._on_sender_clicked)
        self._add_tile.hovered.connect(self._on_sender_hovered)
        self._add_tile.abandoned.connect(self.add_abandoned)
        self._tile_layout.insertWidget(self._apps.pinned_count, self._add_tile)

        self._separator = QWidget()
        self._separator.setFixedSize(2, TILE_H - 24)
        self._separator.setStyleSheet(f"background: {styles.colors().surface_hi};")
        self._tile_layout.insertWidget(self._apps.pinned_count + 1, self._separator)
        self._sync_separator()

        self.setWidget(container)
        self._render_tiles()

    def _make_static_tile(self, app: App) -> AppTile:
        tile = tile_for_app(app, self._scenery, self._heartbeat)
        origin = launcher_of(app)
        if origin is not None:
            tile.show_origin(origin.glyph)
        self._wire(tile)
        return tile

    def _wire(self, tile: AppTile) -> None:
        tile.clicked.connect(self._on_sender_clicked)
        tile.hovered.connect(self._on_sender_hovered)
        tile.right_clicked.connect(self._on_sender_right_clicked)

    def _on_sender_clicked(self) -> None:
        self._activate_index(self._display_index(self.sender()))

    def _on_sender_hovered(self) -> None:
        self._on_tile_hovered(self._display_index(self.sender()))

    def _on_sender_right_clicked(self) -> None:
        self._on_tile_right_clicked(self._display_index(self.sender()))

    @property
    def last_windows(self) -> list[Window]:
        return self._last_windows

    @property
    def hover_gate(self) -> ParkedCursorGate:
        return self._hover_gate

    # ── Navigation / focus ──────────────────────────────────────────────────

    def move(self, delta: int) -> bool:
        new = self._tile_index + delta
        if not (0 <= new <= self._total() - 1):
            return False
        self._tile_index = new
        self._render_tiles()
        return True

    def suppress_hover_until_move(self) -> None:
        self._hover_gate.block_until_moved()

    def set_focused(self, focused: bool, scroll: bool = True) -> None:
        self._focused = focused
        self._render_tiles(scroll=scroll)
        self.focus_changed.emit(focused)

    def select_current(self) -> None:
        self._activate_index(self._tile_index)

    def current_context(self) -> Target | None:
        return self._context_for_index(self._tile_index)

    def current_tile(self) -> AppTile | AddTile | None:
        tiles = self._all_tiles()
        return tiles[self._tile_index] if 0 <= self._tile_index < len(tiles) else None

    def current_is_app(self) -> bool:
        return isinstance(self.current_context(), AppTarget)

    def current_is_add(self) -> bool:
        return isinstance(self.current_context(), AddTileTarget)

    def cursor_index(self) -> int:
        return self._tile_index

    def current_kind(self) -> str:
        if self.current_is_app():
            return TILE_APP
        return TILE_ADD if self.current_is_add() else TILE_WINDOW

    # ── Move mode (TileReorderView) ──────────────────────────────────────────

    def app_tile_count(self) -> int:
        return self._apps.pinned_count

    def current_app_index(self) -> int:
        context = self.current_context()
        return context.index if isinstance(context, AppTarget) else self._tile_index

    def swap_app_tiles(self, i: int, j: int) -> None:
        if not (self._apps.is_pinned(i) and self._apps.is_pinned(j)):
            return
        self._apps.swap(i, j)
        self._tiles[i], self._tiles[j] = self._tiles[j], self._tiles[i]
        lo, hi = sorted((i, j))
        self._tile_layout.removeWidget(self._tiles[lo])
        self._tile_layout.removeWidget(self._tiles[hi])
        self._tile_layout.insertWidget(lo, self._tiles[lo])
        self._tile_layout.insertWidget(hi, self._tiles[hi])
        self._tile_index = j
        self._render_tiles()

    def set_move_mode(self, active: bool) -> None:
        tile = self.current_tile()
        if isinstance(tile, AppTile):
            tile.set_moving(active)

    # ── Tile settings (Tile Settings modal) ───────────────────────────────────

    def _current_static_app(self) -> App | None:
        context = self.current_context()
        return self._apps[context.index] if isinstance(context, AppTarget) else None

    def current_app_name(self) -> str | None:
        app = self._current_static_app()
        return app.name if app else None

    def current_app_color(self) -> str | None:
        app = self._current_static_app()
        return app.color if app else None

    def set_app_color(self, index: int, color: str) -> None:
        if not self._apps.is_pinned(index):
            return
        self._apps.recolour(index, color)
        self._tiles[index].set_color(color)

    def painted_color(self, index: int) -> str:
        return self._tiles[index].painted_color()

    def current_app_minimizes_on_launch(self) -> bool:
        app = self._current_static_app()
        return app.minimizes_on_launch if app else False

    # ── Favorites: pinning, unpinning, games launched from a library ──────────

    def window_for(self, window_id: str) -> Window | None:
        return next((w for w in self._last_windows if w.id == window_id), None)

    def pin_window(self, app: App, window_id: str) -> None:
        tile = self._seat_pinned(app)
        tile.show_status(AppStatus.RUNNING)
        self._pinned_window_ids.add(window_id)
        self._rebuild_dynamic_tiles()
        self._focus(tile)

    def show_picker_on_its_way(self, on_its_way: bool) -> None:
        self._add_tile.set_busy(on_its_way)

    def add_app(self, app: App) -> None:
        self._focus(self._seat_pinned(app))

    def show_launched(self, app: App) -> int:
        index = self._apps.launch(app)
        tile = self._make_static_tile(app)
        self._tiles.append(tile)
        self._tile_layout.insertWidget(
            self._tile_layout.indexOf(self._separator) + len(self._launched_tiles()), tile)
        self._launches.started(app.id, self._clock_ms())
        self._sync_separator()
        self._focus(tile)
        return index

    def pin_launched(self, index: int, app: App) -> None:
        focused = self.current_tile()
        self._launches.forget(self._apps[index].id)
        self._starting.rename(self._apps[index].id, app.id)
        tile = self._tiles.pop(index)
        pinned_index = self._apps.pin_launched(index, app)
        self._tiles.insert(pinned_index, tile)
        self._tile_layout.removeWidget(tile)
        self._tile_layout.insertWidget(pinned_index, tile)
        self._sync_separator()
        self._refocus(focused)

    def unpin_app(self, index: int) -> None:
        if not self._apps.is_pinned(index):
            return
        app = self._apps[index]
        self._pinned_window_ids -= {
            w.id for w in self._last_windows if w.matches_app(app)
        }
        self._discard_tile(index)
        self._rebuild_dynamic_tiles()
        self._clamp_index()
        self._render_tiles()

    def _seat_pinned(self, app: App) -> AppTile:
        self._apps.append(app)
        index = self._apps.pinned_count - 1
        tile = self._make_static_tile(app)
        self._tiles.insert(index, tile)
        self._tile_layout.insertWidget(index, tile)
        return tile

    def _discard_tile(self, index: int) -> None:
        tile = self._tiles.pop(index)
        self._tile_layout.removeWidget(tile)
        tile.deleteLater()
        self._apps.remove(index)

    def _drop_ended_launches(self) -> None:
        now = self._clock_ms()
        ended = [
            index for index in range(self._apps.pinned_count, len(self._apps))
            if self._launches.has_ended(self._apps[index].id, self._is_starting_or_running(index), now)
        ]
        if not ended:
            return
        focused = self.current_tile()
        for index in reversed(ended):
            app_id = self._apps[index].id
            self._launches.forget(app_id)
            self._starting.forget(app_id)
            self._discard_tile(index)
            self._on_launch_ended(app_id)
        self._sync_separator()
        self._refocus(focused)

    def _is_starting_or_running(self, index: int) -> bool:
        return (self._is_still_starting(self._apps[index])
                or self.is_tile_running(index, self._last_windows))

    def _launched_tiles(self) -> list[AppTile]:
        return self._tiles[self._apps.pinned_count:]

    def _display_index(self, tile: QWidget) -> int:
        return self._all_tiles().index(tile)

    def _focus(self, tile: QWidget) -> None:
        self._tile_index = self._display_index(tile)
        self._render_tiles()

    def _refocus(self, tile: QWidget | None) -> None:
        if tile in self._all_tiles():
            self._tile_index = self._display_index(tile)
        self._clamp_index()
        self._render_tiles(scroll=self._focused)

    def _sync_separator(self) -> None:
        self._separator.setVisible(bool(self._launched_tiles() or self._dynamic_tiles))

    def sync_screen_metrics(self) -> None:
        screen_half = target_screen().size().width() // 2
        left, top, right, bottom = self._tile_layout.getContentsMargins()
        if left == screen_half:
            return
        self._tile_layout.setContentsMargins(screen_half, top, screen_half, bottom)
        QTimer.singleShot(0, self.center_current)

    def center_current(self) -> None:
        if not self._focused:
            return
        tiles = self._all_tiles()
        if not (0 <= self._tile_index < len(tiles)):
            return
        tile = tiles[self._tile_index]
        target = tile.x() + tile.width() // 2 - self.viewport().width() // 2
        self._animate_scroll_to(max(0, target))

    def _animate_scroll_to(self, target: int) -> None:
        bar = self.horizontalScrollBar()
        if self._scroll_anim is not None:
            self._scroll_anim.stop()
        anim = QPropertyAnimation(bar, b"value", self)
        anim.setStartValue(bar.value())
        anim.setEndValue(target)
        anim.setDuration(_SCROLL_ANIM_MS)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.start()
        self._scroll_anim = anim

    def set_static_closing(self, idx: int) -> None:
        self._starting.forget(self._apps[idx].id)
        self._tiles[idx].show_status(AppStatus.CLOSING)

    def set_static_starting(self, idx: int) -> None:
        self._starting.started(self._apps[idx].id, self._clock_ms())
        self._tiles[idx].show_status(AppStatus.STARTING)

    def is_closing(self, idx: int) -> bool:
        return idx < len(self._tiles) and self._tiles[idx].status is AppStatus.CLOSING

    def has_dynamic_window(self, win_id: str) -> bool:
        return any(wid == win_id for wid, _, _ in self._dynamic_tiles)

    # ── Status refresh ──────────────────────────────────────────────────────

    def is_running(self, index: int) -> bool:
        return not self._apps.is_pinned(index) or self.is_tile_running(index, self._last_windows)

    def is_tile_running(self, idx: int, windows: Sequence[Window]) -> bool:
        return is_app_running(idx, self._apps, windows, self._app_manager.is_running)

    def status(self, index: int) -> AppStatus:
        if self._is_still_starting(self._apps[index]):
            return AppStatus.STARTING
        if not self.is_running(index):
            return AppStatus.IDLE
        return AppStatus.CLOSING if self.is_closing(index) else AppStatus.RUNNING

    def refresh_status(self) -> None:
        for index, tile in enumerate(self._tiles):
            tile.show_status(self.status(index))
        self._drop_ended_launches()

    def _is_still_starting(self, app: App) -> bool:
        if not self._starting.awaits(app.id):
            return False
        return self._starting.still_starting(
            app.id,
            has_window=self._has_window(app),
            may_still_come=(app.launches_through_steam or self._app_manager.is_running(app.id)
                            or self._processes.runs_the_launch_client_of(app)),
            now_ms=self._clock_ms())

    def _has_window(self, app: App) -> bool:
        pid = self._app_manager.running_pid(app.id)
        shares_its_process_with_other_games = app.steam_app_id is not None
        if any(belongs_to_app(w, app, pid, self._processes) for w in self._last_windows):
            return True
        if pid is None or shares_its_process_with_other_games:
            return False
        return any(w.pid and pid in self._processes.lineage(w.pid) for w in self._last_windows)

    # ── Dynamic tiles (currently open windows) ─────────────────────────────

    def update_windows(self, windows: list[Window]) -> None:
        self._last_windows = windows
        extern_windows = self._reordered(self._external_windows(windows))

        signature = tuple(
            (w.id, w.title, w.desktop_file, w.resource_class) for w in extern_windows
        )
        if signature == self._dyn_signature:
            return
        self._dyn_signature = signature

        self._clear_dynamic_tiles()
        for w in extern_windows:
            tile = self._build_dynamic_tile(w)
            self._tile_layout.addWidget(tile)
            self._dynamic_tiles.append((w.id, w.title, tile))
            self._dynamic_pids[w.id] = w.pid
        self._sync_separator()

        self._clamp_index()
        self._render_tiles()
        logger.debug('Dynamic tiles: %d', len(self._dynamic_tiles))
        self.windows_changed.emit()

    def _rebuild_dynamic_tiles(self) -> None:
        self._dyn_signature = None
        self.update_windows(self._last_windows)

    def _external_windows(self, windows: list[Window]) -> list[Window]:
        running_pids = set(self._app_manager.all_running_pids())

        def _owned_by_running_group(window: Window) -> bool:
            try:
                return bool(running_pids) and os.getpgid(window.pid) in running_pids
            except (OSError, AttributeError):
                return False

        def _a_game_window_of_a_launch(window: Window) -> bool:
            return any(belongs_to_app(window, app, self._app_manager.running_pid(app.id), self._processes)
                       for app in self._apps if app.opens_a_game_without_a_known_window)

        extern = external_windows(
            windows, self._apps,
            lambda w: _owned_by_running_group(w) or _a_game_window_of_a_launch(w))
        if self._pinned_window_ids:
            extern = [w for w in extern if w.id not in self._pinned_window_ids]
        return extern

    def _reordered(self, extern: list[Window]) -> list[Window]:
        seen = {w.id: w for w in extern}
        known = set(self._dyn_order)
        new_windows = [w for w in extern if w.id not in known]
        self._dyn_order = [wid for wid in self._dyn_order if wid in seen] + [w.id for w in new_windows]
        return [seen[wid] for wid in self._dyn_order if wid in seen]

    def _build_dynamic_tile(self, w: Window) -> AppTile:
        app_name = self._icon_resolver.resolve_name(w.desktop_file, w.resource_class)
        if app_name and app_name != w.title:
            combined = f"{app_name} ({w.title})"
        else:
            combined = app_name or w.title
        tile = AppTile(
            name=truncate(combined, _DYN_TILE_MAX_TITLE),
            icon_name='fa5s.window-maximize',
            color=styles.colors().card_solid,
            qicon=self._icon_resolver.resolve_icon(w.desktop_file, w.resource_class, w.pid),
            full_name=combined,
            scenery=self._scenery,
            heartbeat=self._heartbeat,
        )
        tile.show_status(AppStatus.RUNNING)
        self._wire(tile)
        return tile

    # ── Private helpers ─────────────────────────────────────────────────────

    def _first_dynamic_index(self) -> int:
        return len(self._tiles) + 1

    def _total(self) -> int:
        return self._first_dynamic_index() + len(self._dynamic_tiles)

    def _all_tiles(self) -> list[AppTile | AddTile]:
        pinned = self._tiles[:self._apps.pinned_count]
        windows = [tile for _, _, tile in self._dynamic_tiles]
        return [*pinned, self._add_tile, *self._launched_tiles(), *windows]

    def _clamp_index(self) -> None:
        self._tile_index = max(0, min(self._tile_index, self._total() - 1))

    def _render_tiles(self, scroll: bool = True) -> None:
        for i, tile in enumerate(self._all_tiles()):
            tile.set_selected(self._focused and i == self._tile_index)
        focused = self.current_tile()
        if self._focused and focused is not None:
            self._trail.move_to(focused)
        if self._focused and scroll:
            QTimer.singleShot(0, self.center_current)

    def _clear_dynamic_tiles(self) -> None:
        for _, _, tile in self._dynamic_tiles:
            self._tile_layout.removeWidget(tile)
            tile.deleteLater()
        self._dynamic_tiles.clear()
        self._dynamic_pids.clear()

    def _activate_index(self, idx: int) -> None:
        ctx = self._context_for_index(idx)
        if ctx is None:
            return
        self._trail.press()
        if isinstance(ctx, AddTileTarget):
            self.add_requested.emit()
        else:
            self.activated.emit(ctx)

    def _on_tile_hovered(self, idx: int) -> None:
        if not self._hover_gate.lets_through():
            return
        changed = self._tile_index != idx or not self._focused
        self._tile_index = idx
        self._render_tiles(scroll=False)
        QTimer.singleShot(0, self._ensure_tile_visible)
        if changed:
            self.tile_hovered.emit(idx)

    def _ensure_tile_visible(self) -> None:
        tiles = self._all_tiles()
        if 0 <= self._tile_index < len(tiles):
            self.ensureWidgetVisible(tiles[self._tile_index], xMargin=60, yMargin=0)

    def _on_tile_right_clicked(self, idx: int) -> None:
        self._tile_index = idx
        self._render_tiles(scroll=False)
        self.tile_context_menu.emit()

    def _context_for_index(self, idx: int) -> Target | None:
        dyn_windows = [
            Window(id=wid, title=title, pid=self._dynamic_pids.get(wid, 0))
            for wid, title, _ in self._dynamic_tiles
        ]
        return target_at_index(idx, self._apps, dyn_windows, self._find_trigger_for_pid,
                               self._apps.pinned_count)

    def _find_trigger_for_pid(self, pid: int) -> TileTrigger:
        running_ids = set(self._app_manager.running_app_ids())
        pid_to_trigger = {
            self._app_manager.running_pid(app.id): self._apps.trigger_over(app)
            for app in self._apps
            if app.id in running_ids
        }
        return resolve_recall_trigger(pid, pid_to_trigger, self._processes.parent_of)
