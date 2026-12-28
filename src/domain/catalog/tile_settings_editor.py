"""Editing a tile's per-tile settings, in the live model and on disk alike."""

from __future__ import annotations

from domain.catalog.live_catalog import LiveCatalog
from domain.input.recall_shortcut import RecallShortcut
from domain.input.vocabulary import TileTrigger
from domain.menu.ports import TileSettingsStore
from domain.shared.choice import Choice


class TileSettingsEditor:
    def __init__(self, catalog: LiveCatalog, store: TileSettingsStore,
                 recall_shortcut: RecallShortcut) -> None:
        self._catalog = catalog
        self._store   = store
        self._recall_shortcut = recall_shortcut

    def set_color(self, index: int, color: str) -> None:
        self._catalog.recolour(index, color)
        self._store.set_color(index, color)

    def recall_choices(self, index: int) -> list[Choice[TileTrigger]]:
        return self._recall_shortcut.tile_choices(self._catalog[index].recall_menu_trigger)

    def set_recall_trigger(self, index: int, trigger: TileTrigger) -> None:
        self._catalog.set_recall_trigger(index, trigger)
        self._store.set_recall_trigger(index, trigger)

    def set_minimize_on_launch(self, index: int, on: bool) -> None:
        self._catalog.set_minimize_on_launch(index, on)
        self._store.set_minimize_on_launch(index, on)
