"""The ShellIntrospection snapshot of what the Desktop's widgets show right now."""

from __future__ import annotations

from typing import TYPE_CHECKING

from domain.catalog.live_catalog import LiveCatalog
from domain.lifecycle.app_lifecycle import AppLifecycle
from domain.navigation.focus_navigator import FocusNavigator
from domain.shell.introspection import (
    HEADER, LIBRARY, TILES, ConfirmSnapshot, FocusSnapshot, HomeMenuSnapshot, MenuItemSnapshot,
    MenuSectionSnapshot, NotificationsSnapshot, ShellSnapshot, TileMenuSnapshot,
    TileSettingsSnapshot, TileSnapshot,
)
from infrastructure.common.qt.overlays.notifications_overlay import NotificationsOverlay

if TYPE_CHECKING:
    from infrastructure.common.qt.overlays.home_header import HomeHeader
    from .dialog_host_controller import DialogHostController
    from .hint_bar import HintBar
    from .home_surface import HomeSurface
    from .library_shelves import LibraryShelves
    from .surface import DesktopSurface
    from .tile_bar import TileBar


class ShellSnapshots:
    def __init__(
        self,
        *,
        apps: LiveCatalog,
        surface: DesktopSurface,
        home_surface: HomeSurface | None,
        topbar: HomeHeader,
        tilebar: TileBar,
        shelves: LibraryShelves,
        hintbar: HintBar,
        dialogs: DialogHostController,
        nav: FocusNavigator,
        lifecycle: AppLifecycle,
    ) -> None:
        self._apps = apps
        self._surface = surface
        self._home_surface = home_surface
        self._topbar = topbar
        self._tilebar = tilebar
        self._shelves = shelves
        self._hintbar = hintbar
        self._dialogs = dialogs
        self._nav = nav
        self._lifecycle = lifecycle

    def take(self) -> ShellSnapshot:
        tiles = self._tiles()
        return ShellSnapshot(
            desktop_visible=self._surface.is_visible(),
            desktop_mapped=self._surface.is_on_screen(),
            desktop_sunk=self._surface.is_sunk(),
            home_header_mapped=(
                self._home_surface is not None and self._home_surface.is_on_screen()
            ),
            hint_bar_mapped=self._hintbar.is_on_screen(),
            hint_bar_shows_app=self._hintbar.shows_app_hints(),
            home_menu=self._home_menu(),
            tile_menu=self._tile_menu(),
            tile_settings=self._tile_settings(),
            confirm=self._confirm(),
            notifications=self._notifications(),
            focus=self._focus(tiles),
            tiles=tiles,
            foreground=current.name if (current := self._lifecycle.current_app()) else None,
            shelves=self._shelves.count,
        )

    def _tiles(self) -> tuple[TileSnapshot, ...]:
        windows = self._tilebar.last_windows
        return tuple(
            TileSnapshot(index=i, app_id=app.id, name=app.name,
                         running=self._tilebar.is_tile_running(i, windows),
                         color=self._tilebar.painted_color(i))
            for i, app in enumerate(self._apps)
        )

    def _home_menu(self) -> HomeMenuSnapshot:
        if self._home_surface is None or not self._home_surface.is_open():
            return HomeMenuSnapshot(open=False)
        content = self._home_surface.menu_content
        return HomeMenuSnapshot(
            open=True,
            sections=tuple(
                MenuSectionSnapshot(
                    kind=str(zone.kind),
                    columns=zone.columns,
                    items=tuple(
                        MenuItemSnapshot(
                            label=item.label,
                            action=item.action,
                            focused=(zone_index == content.active
                                     and item_index == zone.index),
                        )
                        for item_index, item in enumerate(zone.items)
                    ),
                )
                for zone_index, zone in enumerate(content.zones)
            ),
        )

    def _tile_menu(self) -> TileMenuSnapshot:
        popover = self._dialogs.active_tile_popover
        if popover is None:
            return TileMenuSnapshot(open=False)
        return TileMenuSnapshot(
            open=True,
            items=tuple(
                MenuItemSnapshot(label=item.label, action=item.action,
                                 focused=(index == popover.focused_index))
                for index, item in enumerate(popover.items)
            ),
        )

    def _tile_settings(self) -> TileSettingsSnapshot:
        settings = self._dialogs.active_tile_settings
        if settings is None:
            return TileSettingsSnapshot(open=False)
        picker = settings.picker
        if picker is None:
            return TileSettingsSnapshot(
                open=True, section=settings.focused_section, color=settings.color or '')
        return TileSettingsSnapshot(
            open=True,
            section=picker.focused_section,
            color=settings.color or '',
            picker_open=True,
            colors=picker.palette,
            columns=picker.columns,
            focused_color=picker.color_under_cursor,
        )

    def _confirm(self) -> ConfirmSnapshot:
        dialog = self._dialogs.active_confirm
        if dialog is None:
            return ConfirmSnapshot(open=False)
        return ConfirmSnapshot(
            open=True,
            question=dialog.question,
            confirm_focused=dialog.confirm_focused,
        )

    def _notifications(self) -> NotificationsSnapshot:
        overlay = self._dialogs.active_topbar_overlay
        if not isinstance(overlay, NotificationsOverlay):
            return NotificationsSnapshot(open=False)
        return NotificationsSnapshot(open=True, summaries=overlay.summaries)

    def _focus(self, tiles: tuple[TileSnapshot, ...]) -> FocusSnapshot:
        header_index = self._nav.topbar_index
        if header_index is not None:
            return FocusSnapshot(
                zone=HEADER, header_action=self._topbar.action_key_at(header_index))
        shelf = self._nav.shelf
        if shelf is not None:
            game = self._shelves.current_game(shelf)
            return FocusSnapshot(zone=LIBRARY, cursor=self._shelves.cursor(shelf),
                                 shelf=self._shelves.launcher(shelf),
                                 game=game.app.name)
        tile_index = (
            self._tilebar.current_app_index() if self._tilebar.current_is_app() else None)
        on_a_known_tile = tile_index is not None and tile_index < len(tiles)
        return FocusSnapshot(
            zone=TILES,
            cursor=self._tilebar.cursor_index(),
            kind=self._tilebar.current_kind(),
            tile_index=tile_index,
            app_id=tiles[tile_index].app_id if on_a_known_tile else None,
        )
