"""Editing a tile's per-tile settings, in the live model and on disk alike."""

from __future__ import annotations

from dataclasses import replace

from domain.catalog.live_catalog import LiveCatalog
from domain.input.vocabulary import TileTrigger
from domain.menu.ports import TileSettingsStore
from domain.provisioning.library_shortcuts import LibraryShortcuts
from domain.shared.choice import Choice


class TileSettingsEditor:
    def __init__(self, catalog: LiveCatalog, store: TileSettingsStore,
                 library_shortcuts: LibraryShortcuts) -> None:
        self._catalog = catalog
        self._store   = store
        self._library_shortcuts = library_shortcuts

    def set_color(self, index: int, color: str) -> None:
        self._change(index, color=color)

    def recall_choices(self, index: int) -> list[Choice[TileTrigger]]:
        return self._library_shortcuts.tile_choices(self._catalog[index])

    def set_recall_trigger(self, index: int, trigger: TileTrigger) -> None:
        self._change(index, recall_menu_trigger=trigger)

    def set_minimize_on_launch(self, index: int, on: bool) -> None:
        self._change(index, minimizes_on_launch=on)

    def _change(self, index: int, **settings: object) -> None:
        before = self._catalog[index]
        after = replace(before, **settings)
        self._catalog.put(index, after)
        self._store.save(index, after.entry_changes_since(before))
