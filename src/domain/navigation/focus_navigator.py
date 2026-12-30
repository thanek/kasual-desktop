"""Focus navigation between the top bar, the favorites and the library shelves, driven by abstract events."""

from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum

from domain.input.pad_control import PadControl
from kasual_kit.navigation import Event
from domain.navigation import hints
from domain.navigation.bar_views import (
    HintBarView, PageScrollView, PageSpot, ShelvesFocusView, TileFocusView, TopBarView,
)
from domain.navigation.shelf_grid import grid_step
from domain.shared.feedback import Cue, Feedback


class _Mode(StrEnum):
    TILES   = "tiles"
    TOPBAR  = "topbar"
    LIBRARY = "library"


_SCROLL_DIRECTIONS = {Event.SCROLL_UP: -1, Event.SCROLL_DOWN: +1}


class _NoShelves:
    count = 0
    columns = 1
    focused = None

    def set_focused(self, _shelf: int | None) -> None:
        pass


class FocusNavigator:
    def __init__(
        self,
        tilebar: TileFocusView,
        topbar: TopBarView,
        on_tile_menu: Callable[[], None],
        feedback: Feedback,
        gamepad: PadControl | None = None,
        hint_bar: HintBarView | None = None,
        on_topbar_menu: Callable[[int], None] | None = None,
        shelves: ShelvesFocusView | None = None,
        on_shelf_menu: Callable[[int], None] | None = None,
        page: PageScrollView | None = None,
    ) -> None:
        self._tilebar      = tilebar
        self._topbar       = topbar
        self._on_tile_menu = on_tile_menu
        self._on_topbar_menu = on_topbar_menu
        self._feedback     = feedback
        self._gamepad      = gamepad
        self._hint_bar     = hint_bar
        self._shelves      = shelves or _NoShelves()
        self._on_shelf_menu = on_shelf_menu
        self._page         = page
        self._mode         = _Mode.TILES
        self._topbar_index = 0
        self._shelf        = 0

    @property
    def in_tiles(self) -> bool:
        return self._mode == _Mode.TILES

    @property
    def topbar_index(self) -> int | None:
        return self._topbar_index if self._mode == _Mode.TOPBAR else None

    @property
    def shelf(self) -> int | None:
        return self._shelf if self._mode == _Mode.LIBRARY else None

    def handle_pad(self, event: str) -> None:
        if event in _SCROLL_DIRECTIONS:
            self._scroll_page(_SCROLL_DIRECTIONS[event])
        elif self._mode == _Mode.TILES:
            self._handle_tiles(event)
        elif self._mode == _Mode.TOPBAR:
            self._handle_topbar(event)
        else:
            self._handle_library(event)

    def _handle_tiles(self, event: str) -> None:
        if event == Event.LEFT:
            self._move_tiles(-1)
        elif event == Event.RIGHT:
            self._move_tiles(+1)
        elif event in (Event.UP, Event.SECTION_PREV) and self._topbar.count:
            self._mode = _Mode.TOPBAR
            self._topbar_index = self._topbar.default_index
            self._moved()
        elif event in (Event.DOWN, Event.SECTION_NEXT) and self._shelves.count:
            self._enter_shelf(0)
        elif event == Event.SELECT:
            self._tilebar.select_current()
        elif event == Event.ACTIONS:
            self._on_tile_menu()
        elif event == Event.ESCAPE_HOME and self._gamepad is not None:
            self._gamepad.trigger_home()

    def _move_tiles(self, delta: int) -> None:
        if self._tilebar.move(delta):
            self._feedback.play(Cue.CURSOR)
        self._sync_hints()

    def _handle_topbar(self, event: str) -> None:
        if event == Event.LEFT:
            self._topbar_index = (self._topbar_index - 1) % self._topbar.count
            self._moved()
        elif event == Event.RIGHT:
            self._topbar_index = (self._topbar_index + 1) % self._topbar.count
            self._moved()
        elif event in (Event.DOWN, Event.CANCEL, Event.SECTION_NEXT):
            self._mode = _Mode.TILES
            self._moved()
        elif event == Event.SELECT:
            self._topbar.trigger(self._topbar_index)
        elif event == Event.ACTIONS and self._on_topbar_menu is not None:
            self._on_topbar_menu(self._topbar_index)

    def _handle_library(self, event: str) -> None:
        if event in (Event.LEFT, Event.RIGHT, Event.UP, Event.DOWN):
            self._step_in_shelf(event)
        elif event == Event.SECTION_PREV:
            self._leave_shelf_upwards()
        elif event == Event.SECTION_NEXT and self._shelf + 1 < self._shelves.count:
            self._enter_shelf(self._shelf + 1)
        elif event == Event.CANCEL:
            self._mode = _Mode.TILES
            self._moved()
        elif event == Event.SELECT:
            self._shelves.select(self._shelf)
        elif event == Event.ACTIONS and self._on_shelf_menu is not None:
            self._on_shelf_menu(self._shelf)

    def _step_in_shelf(self, event: str) -> None:
        here = self._shelves.cursor(self._shelf)
        there = grid_step(here, self._shelves.size(self._shelf), self._shelves.columns, event)
        if there is None and event == Event.UP:
            self._leave_shelf_upwards()
        elif there is None and self._shelf + 1 < self._shelves.count:
            self._enter_shelf(self._shelf + 1)
        elif there is not None and there != here:
            self._shelves.set_cursor(self._shelf, there)
            self._feedback.play(Cue.CURSOR)

    def _scroll_page(self, direction: int) -> None:
        if self._page is None:
            return
        self._page.scroll(direction)
        if self._mode == _Mode.TOPBAR:
            return
        spot = self._page.spot_in_sight(self.shelf)
        if spot is not None:
            self._anchor_at(spot)

    def _anchor_at(self, spot: PageSpot) -> None:
        if spot.shelf is None:
            self._mode = _Mode.TILES
        else:
            self._mode = _Mode.LIBRARY
            self._shelf = spot.shelf
            self._shelves.set_cursor(spot.shelf, spot.index)
        self.render()

    def _leave_shelf_upwards(self) -> None:
        if self._shelf == 0:
            self._mode = _Mode.TILES
            self._moved()
        else:
            self._enter_shelf(self._shelf - 1)

    def _enter_shelf(self, shelf: int) -> None:
        self._mode = _Mode.LIBRARY
        self._shelf = shelf
        self._moved()

    def render(self) -> None:
        self._tilebar.set_focused(self._mode == _Mode.TILES)
        self._shelves.set_focused(self.shelf)
        self._topbar.set_selected(self.topbar_index)
        self._sync_hints()

    def _sync_hints(self) -> None:
        if self._hint_bar is None:
            return
        self._hint_bar.show_hints(self._current_hints())

    def _current_hints(self):
        if self._mode == _Mode.LIBRARY:
            return hints.LIBRARY
        if self._mode == _Mode.TILES:
            tiles = hints.TILES_ADD if self._tilebar.current_is_add() else hints.TILES
            return hints.with_shelves_below(tiles) if self._shelves.count else tiles
        if self._topbar.has_menu_at(self._topbar_index):
            return hints.TOPBAR_POWER
        return hints.TOPBAR

    def _moved(self) -> None:
        self.render()
        self._feedback.play(Cue.CURSOR)

    def hover_tiles(self) -> None:
        if self._mode != _Mode.TILES:
            self._mode = _Mode.TILES
            self._topbar.set_selected(None)
            self._shelves.set_focused(None)
            self._tilebar.set_focused(True, scroll=False)
        self._sync_hints()
        self._feedback.play(Cue.CURSOR)

    def hover_shelf(self, shelf: int) -> None:
        if self._mode != _Mode.LIBRARY or self._shelf != shelf:
            self._mode = _Mode.LIBRARY
            self._shelf = shelf
            self.render()
        self._feedback.play(Cue.CURSOR)

    def hover_topbar(self, idx: int) -> None:
        if self._mode != _Mode.TOPBAR or self._topbar_index != idx:
            self._mode = _Mode.TOPBAR
            self._topbar_index = idx
            self._moved()

    def focus_tiles(self) -> None:
        self._mode = _Mode.TILES

    def focus_shelf(self, shelf: int) -> None:
        self._mode = _Mode.LIBRARY
        self._shelf = shelf

    def focus_topbar(self) -> None:
        self._mode = _Mode.TOPBAR
        self.render()

    def focus_topbar_at(self, idx: int) -> None:
        self._mode = _Mode.TOPBAR
        self._topbar_index = idx

    def follow_focused_shelf(self) -> None:
        if self._mode != _Mode.LIBRARY:
            return
        if self._shelves.focused is None:
            self._mode = _Mode.TILES
            self.render()
        else:
            self._shelf = self._shelves.focused
