from domain.catalog.app_status import AppStatus
from domain.catalog.app import App
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.game_library import GameShelf
from infrastructure.common.qt.desktop.library_shelves import LibraryShelves
from infrastructure.common.qt.ui.hover import ParkedCursorGate
from tests.pointer import pointer_at


def _shelf(launcher, *names):
    return GameShelf(launcher, [
        CandidateApp(key=f"{launcher}_{name}", app=App(name=name, command="x"),
                     order=0, default_selected=False)
        for name in names])


def _shelves(qapp, *shelves):
    widget = LibraryShelves(None, ParkedCursorGate())
    widget.show_shelves(list(shelves))
    return widget


def test_each_library_with_games_gets_a_shelf(qapp):
    widget = _shelves(qapp, _shelf("Steam", "Portal", "Doom"), _shelf("Heroic"))
    assert widget.count == 1
    assert widget.launcher(0) == "Steam"
    assert widget.size(0) == 2


def test_the_tiles_fill_rows_as_wide_as_the_columns(qapp):
    widget = _shelves(qapp, _shelf("Steam", *"ABCDE"))
    widget.lay_out(columns=2, left_margin=0)
    held = widget._shelves[0]
    cells = [held.grid.getItemPosition(held.grid.indexOf(tile))[:2] for tile in held.tiles]
    assert cells == [(0, 0), (0, 1), (1, 0), (1, 1), (2, 0)]


def test_a_rescan_keeps_the_cursor_on_the_same_game(qapp):
    widget = _shelves(qapp, _shelf("Steam", "B", "C"))
    widget.set_cursor(0, 1)
    widget.show_shelves([_shelf("Steam", "A", "B", "C")])
    assert widget.current_game(0).app.name == "C"


def test_the_focus_stays_on_its_library_when_another_appears_above(qapp):
    widget = _shelves(qapp, _shelf("Heroic", "Portal"))
    widget.set_focused(0)
    widget.show_shelves([_shelf("Steam", "Doom"), _shelf("Heroic", "Portal")])
    assert widget.focused == 1
    assert widget._shelves[1].tiles[0]._is_selected


def test_the_focus_is_given_up_when_its_library_disappears(qapp):
    widget = _shelves(qapp, _shelf("Steam", "Doom"), _shelf("Heroic", "Portal"))
    widget.set_focused(1)
    widget.show_shelves([_shelf("Steam", "Doom")])
    assert widget.focused is None


def test_selecting_asks_to_play_the_game_under_the_cursor(qapp):
    widget = _shelves(qapp, _shelf("Steam", "Portal", "Doom"))
    played = []
    widget.play_requested.connect(played.append)
    widget.set_cursor(0, 1)
    widget.select(0)
    assert [game.app.name for game in played] == ["Doom"]


def test_only_the_focused_shelf_highlights_its_cursor(qapp):
    widget = _shelves(qapp, _shelf("Steam", "Portal", "Doom"))
    widget.set_focused(0)
    assert widget._shelves[0].tiles[0]._is_selected
    widget.set_focused(None)
    assert not widget._shelves[0].tiles[0]._is_selected


def test_hovering_a_tile_moves_the_cursor_and_reports_the_shelf(qapp):
    widget = _shelves(qapp, _shelf("Steam", "Portal", "Doom"))
    hovered = []
    widget.hovered.connect(hovered.append)
    widget._shelves[0].tiles[1].hovered.emit()
    assert widget.cursor(0) == 1
    assert hovered == [0]


def test_tiles_replaced_under_a_parked_cursor_do_not_take_the_focus(qapp):
    widget = _shelves(qapp, _shelf("Steam", "Portal"))
    widget.show_shelves([_shelf("Steam", "Doom", "Portal")])
    widget._shelves[0].tiles[0].hovered.emit()
    assert widget.current_game(0).app.name == "Portal"


def test_a_hover_under_a_parked_cursor_is_ignored(qapp):
    gate = ParkedCursorGate()
    widget = LibraryShelves(None, gate)
    widget.show_shelves([_shelf("Steam", "Portal", "Doom")])
    widget.show()
    pointer_at(widget, 5, 5)
    gate.block_until_moved()
    pointer_at(widget, 5, 5)
    widget._shelves[0].tiles[1].hovered.emit()
    assert widget.cursor(0) == 0


def test_a_tile_shows_whether_its_game_is_running(qapp):
    widget = _shelves(qapp, _shelf("Steam", "Portal", "Doom"))
    widget.show_statuses(
        lambda game: AppStatus.RUNNING if game.app.name == "Doom" else AppStatus.IDLE)
    assert [tile.status for tile in widget._shelves[0].tiles] == [AppStatus.IDLE, AppStatus.RUNNING]
    widget.show_statuses(lambda _game: AppStatus.IDLE)
    assert [tile.status for tile in widget._shelves[0].tiles] == [AppStatus.IDLE, AppStatus.IDLE]


def _page(qapp, *shelves):
    from domain.catalog.catalog import AppCatalog
    from domain.catalog.live_catalog import LiveCatalog
    from unittest.mock import MagicMock
    from infrastructure.common.qt.desktop.shelf_page import ShelfPage
    from infrastructure.common.qt.desktop.tile_bar import TileBar
    tilebar = TileBar(apps=LiveCatalog(AppCatalog(())), app_manager=MagicMock())
    widget = _shelves(qapp, *shelves)
    page = ShelfPage(tilebar, widget)
    page.resize(1280, 720)
    page.show()
    qapp.processEvents()
    return page, widget


def test_the_right_stick_glides_the_page_down(qapp):
    page, _ = _page(qapp, _shelf("Steam", *"ABCDEFGHIJKLMNOPQRSTUVWX"))
    page.scroll(+1)
    page.scroll(+1)
    assert page._stick_target == 2 * 72
    page._stick_anim.setCurrentTime(page._stick_anim.duration())
    assert page.verticalScrollBar().value() == 2 * 72


def test_a_visible_focus_stays_put_while_scrolling(qapp):
    page, _ = _page(qapp, _shelf("Steam", *"ABCDEFGHIJKLMNOPQRSTUVWX"))
    page.scroll(+1)
    assert page.spot_in_sight(None) is None


def test_scrolling_the_favorites_away_lands_the_focus_on_the_library(qapp):
    page, _ = _page(qapp, _shelf("Steam", *"ABCDEFGHIJKLMNOPQRSTUVWX"))
    for _ in range(20):
        page.scroll(+1)
    spot = page.spot_in_sight(None)
    assert spot is not None and spot.shelf == 0


def test_turning_labels_off_hides_the_favorites_and_library_titles(qapp):
    page, widget = _page(qapp, _shelf("Steam", "Portal"))
    page.sync_shelves(titles_shown=False)
    assert page._favorites_title.isHidden()
    assert widget._shelves[0].title.isHidden()


def test_a_shelf_built_while_labels_are_off_comes_without_its_title(qapp):
    widget = LibraryShelves(None, ParkedCursorGate())
    widget.show_titles(False)
    widget.show_shelves([_shelf("Steam", "Portal")])
    assert widget._shelves[0].title.isHidden()
