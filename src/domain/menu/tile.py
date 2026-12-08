"""Tile Popover menu composition — which items appear for a focused tile.

Labels keep the "Desktop" translation context so the existing locale entries
keep resolving.
"""

from collections.abc import Callable

from domain.catalog.target import AddTileTarget, AppTarget, LibraryTarget, Target
from domain.menu.entry import (
    SETTINGS, CLOSE, FAVORITE, LAUNCH, MOVE, PIN, RESTORE, SEPARATOR, UNPIN,
)
from domain.menu.item import MenuItem
from domain.shared.i18n import translate

_SEPARATOR = MenuItem("", SEPARATOR)


def _add_to_favorites(target: AppTarget | LibraryTarget) -> MenuItem:
    return MenuItem(translate("Desktop", "Add to favorites"), FAVORITE, target=target)


def tile_menu_for(
    target: Target, is_running: Callable[[int], bool]
) -> list[MenuItem]:
    """*is_running* is only meaningful for an AppTarget; a WindowTarget is already
    running and an AddTileTarget has no menu."""
    if isinstance(target, AddTileTarget):
        return []
    running = is_running(target.index) if isinstance(target, AppTarget) else True
    return compose_tile_menu(target, running)


def compose_tile_menu(target: Target, is_running: bool) -> list[MenuItem]:
    """Lifecycle action(s), a separator, then the management group."""
    return [*lifecycle_menu(target, is_running), _SEPARATOR, *tile_management_menu(target)]


def lifecycle_menu(target: Target | LibraryTarget, is_running: bool) -> list[MenuItem]:
    if isinstance(target, AppTarget | LibraryTarget) and not is_running:
        return [MenuItem(translate("Desktop", "Launch"), LAUNCH, target=target)]
    return [
        MenuItem(translate("Desktop", "Restore"), RESTORE, target=target),
        MenuItem(translate("Desktop", "Close"), CLOSE, target=target),
    ]


def tile_management_menu(target: Target) -> list[MenuItem]:
    if isinstance(target, AppTarget) and not target.pinned:
        return [_add_to_favorites(target)]
    if isinstance(target, AppTarget):
        return [
            MenuItem(translate("Desktop", "Move"), MOVE, target=target),
            MenuItem(translate("Desktop", "Settings"), SETTINGS, target=target),
            MenuItem(translate("Desktop", "Unpin"), UNPIN, target=target),
        ]
    return [MenuItem(translate("Desktop", "Pin to menu"), PIN, target=target)]


def library_menu(target: LibraryTarget) -> list[MenuItem]:
    lifecycle = lifecycle_menu(target, target.running)
    return lifecycle if target.favorite else [*lifecycle, _add_to_favorites(target)]
