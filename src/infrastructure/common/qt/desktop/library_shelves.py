"""The games of each scanned library, one titled grid of tiles per launcher."""

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QGridLayout, QLabel, QVBoxLayout, QWidget

from domain.catalog.app_status import AppStatus
from domain.navigation.bar_views import ShelvesFocusView
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.game_library import GameShelf
from domain.provisioning.recommended_apps import library_title
from infrastructure.common.qt._meta import ProtocolQtMeta
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.effects.focus_trail import FocusTrail
from infrastructure.common.qt.ui.hover import ParkedCursorGate
from infrastructure.common.qt.ui.scenery import Scenery
from .app_tile import AppTile, tile_for_app
from .heartbeat import Heartbeat
from .tile_ground import TileGround

logger = logging.getLogger(__name__)

_TITLE_PX = 32
_SHELF_SPACING = 12
_ROOM_FOR_THE_GLOW = 40


class ShelfTitle(QLabel):
    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.set_focused(False)

    def set_focused(self, focused: bool) -> None:
        color = styles.colors().text if focused else styles.colors().text_soft
        self.setStyleSheet(styles.label(_TITLE_PX, color))


@dataclass
class _Shelf:
    shelf:  GameShelf
    title:  ShelfTitle
    grid:   QGridLayout
    tiles:  list[AppTile] = field(default_factory=list)
    cursor: int = 0


class LibraryShelves(QWidget, ShelvesFocusView, metaclass=ProtocolQtMeta):
    hovered        = pyqtSignal(int)
    play_requested = pyqtSignal(object)
    menu_requested = pyqtSignal(int)
    cursor_shown   = pyqtSignal(object)

    def __init__(self, scenery: Scenery | None, hover_gate: ParkedCursorGate,
                 trail: FocusTrail | None = None, heartbeat: Heartbeat | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")
        self._scenery = scenery
        self._hover_gate = hover_gate
        self._trail = trail or FocusTrail()
        self._heartbeat = heartbeat or Heartbeat()
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(_SHELF_SPACING)
        self._shelves: list[_Shelf] = []
        self._signature: tuple = ()
        self._columns = 1
        self._left_margin = 0
        self._focused: int | None = None
        self._titles_shown = True

    @property
    def count(self) -> int:
        return len(self._shelves)

    @property
    def columns(self) -> int:
        return self._columns

    @property
    def focused(self) -> int | None:
        return self._focused

    def size(self, shelf: int) -> int:
        return len(self._shelves[shelf].tiles)

    def cursor(self, shelf: int) -> int:
        return self._shelves[shelf].cursor

    def set_cursor(self, shelf: int, index: int) -> None:
        self._shelves[shelf].cursor = index
        self._render()

    def set_focused(self, shelf: int | None) -> None:
        self._focused = shelf
        self._render()

    def select(self, shelf: int) -> None:
        self._trail.press()
        self.play_requested.emit(self.current_game(shelf))

    def launcher(self, shelf: int) -> str:
        return self._shelves[shelf].shelf.launcher

    def current_game(self, shelf: int) -> CandidateApp:
        held = self._shelves[shelf]
        return held.shelf.games[held.cursor]

    def tiles(self, shelf: int) -> Sequence[QWidget]:
        return self._shelves[shelf].tiles

    def current_tile(self, shelf: int) -> AppTile:
        held = self._shelves[shelf]
        return held.tiles[held.cursor]

    def show_statuses(self, status_of: Callable[[CandidateApp], AppStatus]) -> None:
        for held in self._shelves:
            for game, tile in zip(held.shelf.games, held.tiles):
                tile.show_status(status_of(game))

    def show_shelves(self, shelves: Sequence[GameShelf]) -> None:
        shown = [shelf for shelf in shelves if shelf.games]
        signature = tuple(
            (shelf.launcher, tuple((g.key, g.app.name, g.app.icon_theme) for g in shelf.games))
            for shelf in shown)
        if signature == self._signature:
            return
        self._signature = signature
        logger.info("Libraries shown: %s", ", ".join(f"{s.launcher} ({len(s.games)})" for s in shown) or "none")
        focused_launcher = None if self._focused is None else self.launcher(self._focused)
        cursors = {held.shelf.launcher: held.shelf.games[held.cursor].key for held in self._shelves}
        self._clear()
        for shelf in shown:
            self._shelves.append(self._build(shelf, cursors.get(shelf.launcher)))
        self._focused = next(
            (number for number, shelf in enumerate(shown) if shelf.launcher == focused_launcher), None)
        tiles_replaced_under_the_pointer = bool(cursors)
        if tiles_replaced_under_the_pointer:
            self._hover_gate.block_until_moved()
        self._place_tiles()
        self._render()

    def show_titles(self, shown: bool) -> None:
        self._titles_shown = shown
        for held in self._shelves:
            held.title.setVisible(shown)

    def lay_out(self, columns: int, left_margin: int) -> None:
        self._left_margin = left_margin
        for held in self._shelves:
            self._indent(held)
        if columns != self._columns:
            self._columns = columns
            self._place_tiles()

    def _indent(self, held: _Shelf) -> None:
        held.title.setContentsMargins(self._left_margin, 0, 0, 0)
        held.grid.setContentsMargins(self._left_margin, _ROOM_FOR_THE_GLOW, 0, _ROOM_FOR_THE_GLOW)

    def _build(self, shelf: GameShelf, cursor_key: str | None) -> _Shelf:
        title = ShelfTitle(library_title(shelf.launcher))
        title.setVisible(self._titles_shown)
        grid_holder = TileGround()
        grid = QGridLayout(grid_holder)
        grid.setSpacing(0)
        grid.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self._layout.addWidget(title)
        self._layout.addWidget(grid_holder)
        held = _Shelf(shelf, title, grid)
        self._indent(held)
        shelf_number = len(self._shelves)
        for index, game in enumerate(shelf.games):
            tile = tile_for_app(game.app, self._scenery, self._heartbeat)
            tile.hovered.connect(lambda s=shelf_number, i=index: self._on_hovered(s, i))
            tile.clicked.connect(lambda s=shelf_number, i=index: self._on_clicked(s, i))
            tile.right_clicked.connect(lambda s=shelf_number, i=index: self._on_right_clicked(s, i))
            held.tiles.append(tile)
            if game.key == cursor_key:
                held.cursor = index
        return held

    def _clear(self) -> None:
        while self._layout.count():
            widget = self._layout.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()
        self._shelves = []

    def _place_tiles(self) -> None:
        for held in self._shelves:
            for index, tile in enumerate(held.tiles):
                held.grid.addWidget(tile, *divmod(index, self._columns))

    def _render(self) -> None:
        for number, held in enumerate(self._shelves):
            focused = number == self._focused
            held.title.set_focused(focused)
            for index, tile in enumerate(held.tiles):
                tile.set_selected(focused and index == held.cursor)
        if self._focused is not None and self._focused < self.count:
            focused_tile = self.current_tile(self._focused)
            self._trail.move_to(focused_tile)
            self.cursor_shown.emit(focused_tile)

    def _on_hovered(self, shelf: int, index: int) -> None:
        if not self._hover_gate.lets_through():
            return
        self._point_at(shelf, index)

    def _point_at(self, shelf: int, index: int) -> None:
        changed = self._focused != shelf or self._shelves[shelf].cursor != index
        self._shelves[shelf].cursor = index
        self._render()
        if changed:
            self.hovered.emit(shelf)

    def _on_clicked(self, shelf: int, index: int) -> None:
        self._point_at(shelf, index)
        self.select(shelf)

    def _on_right_clicked(self, shelf: int, index: int) -> None:
        self._point_at(shelf, index)
        self.menu_requested.emit(shelf)
