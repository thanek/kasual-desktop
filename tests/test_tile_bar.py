"""
Testy TileBar — guard sygnatury (zapobiega resetowi animacji marquee)
oraz emisja sygnału windows_changed (w tym przy pustej liście okien).
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from dataclasses import replace
from unittest.mock import MagicMock
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.desktop.tile_bar import TileBar
from tests.pointer import pointer_at
from infrastructure.common.qt.desktop.app_tile import AddTile, AppTile
from domain.catalog.app import App
from domain.catalog.app_status import AppStatus
from domain.catalog.catalog import AppCatalog
from domain.catalog.live_catalog import LiveCatalog
from domain.catalog.target import AddTileTarget, AppTarget, WindowTarget
from domain.catalog.window import Window
from domain.catalog.window_rules import ProcessTree


def _win(id_: str, title: str = "App") -> Window:
    """Minimalne okno domenowe — pid=0 omija getpgid i sprawdzenia AppManagera."""
    return Window(id=id_, title=title, pid=0)


@pytest.fixture
def app_manager():
    mgr = MagicMock()
    mgr.all_running_pids.return_value = []
    mgr.is_running.return_value = False
    mgr.running_app_ids.return_value = []
    return mgr


@pytest.fixture
def bar(qapp, app_manager):
    return TileBar(apps=LiveCatalog(AppCatalog(())), app_manager=app_manager)


# ── Guard sygnatury ────────────────────────────────────────────────────────────

class TestSignatureGuard:
    """Identyczna lista okien nie może burzyć i budować kafli od nowa —
    to był korzeń problemu resetowania animacji marquee przy każdym 3-sekundowym
    odświeżeniu listy okien przez KWin."""

    def test_pierwsze_wywolanie_buduje_kafel(self, bar):
        bar.update_windows([_win("1")])
        assert len(bar._dynamic_tiles) == 1

    def test_identyczne_wywolanie_nie_przebudowuje(self, bar):
        bar.update_windows([_win("1", "Długa nazwa")])
        original_tile = bar._dynamic_tiles[0][2]

        bar.update_windows([_win("1", "Długa nazwa")])  # ta sama sygnatura

        assert bar._dynamic_tiles[0][2] is original_tile   # ten sam obiekt AppTile

    def test_zmiana_tytulu_wywoluje_przebudowe(self, bar):
        bar.update_windows([_win("1", "Stary tytuł")])
        original_tile = bar._dynamic_tiles[0][2]

        bar.update_windows([_win("1", "Nowy tytuł")])   # inna sygnatura

        assert bar._dynamic_tiles[0][2] is not original_tile

    def test_identyczne_wywolanie_nie_emituje_sygnalu(self, bar):
        bar.update_windows([_win("1")])

        received = []
        bar.windows_changed.connect(lambda: received.append(1))
        bar.update_windows([_win("1")])   # bez zmian

        assert received == []


# ── Emisja windows_changed ─────────────────────────────────────────────────────

class TestWindowsChangedSignal:
    """windows_changed musi być emitowany przy każdej prawdziwej przebudowie —
    w tym przy przejściu do pustej listy, żeby AppLifecycle.check_active_dyn_gone
    uruchomił się gdy ostatnie otwarte okno zostanie zamknięte."""

    def test_emitowany_gdy_okna_dodane(self, bar):
        received = []
        bar.windows_changed.connect(lambda: received.append(1))

        bar.update_windows([_win("1")])

        assert received == [1]

    def test_emitowany_gdy_ostatnie_okno_zamkniete(self, bar):
        bar.update_windows([_win("1")])   # punkt startowy

        received = []
        bar.windows_changed.connect(lambda: received.append(1))
        bar.update_windows([])            # ostatnie okno zniknęło

        assert received == [1]

    def test_emitowany_gdy_okno_zastapione(self, bar):
        bar.update_windows([_win("1")])

        received = []
        bar.windows_changed.connect(lambda: received.append(1))
        bar.update_windows([_win("2")])   # inne okno

        assert received == [1]

    def test_dynamiczne_kafle_czyszczone_przy_pustej_liscie(self, bar):
        bar.update_windows([_win("1")])
        bar.update_windows([])

        assert bar._dynamic_tiles == []


# ── Stable dynamic-tile order (first-seen order) ───────────────────────────────

class TestDynamicTileOrder:
    """Dynamic-tile order must stay stable across Z-order changes
    (Windows EnumWindows returns windows in Z-order, KWin in creation order).
    A new window appends to the end; a disappearing window doesn't shift the rest."""

    def _ids(self, bar) -> list[str]:
        return [wid for wid, _, _ in bar._dynamic_tiles]

    def test_order_kept_when_z_order_reversed(self, bar):
        # First refresh establishes the order [1, 2, 3]
        bar.update_windows([_win("1"), _win("2"), _win("3")])
        assert self._ids(bar) == ["1", "2", "3"]

        # Next refresh with reversed Z-order (window 3 activated) must not
        # reshuffle the tiles — first-seen order wins.
        bar.update_windows([_win("3"), _win("2"), _win("1")])
        assert self._ids(bar) == ["1", "2", "3"]

    def test_new_window_appends_at_end(self, bar):
        bar.update_windows([_win("1"), _win("2")])
        # New window "3" appears at the end, regardless of Z-order
        bar.update_windows([_win("3"), _win("1"), _win("2")])
        assert self._ids(bar) == ["1", "2", "3"]

    def test_disappeared_window_keeps_rest_in_place(self, bar):
        bar.update_windows([_win("1"), _win("2"), _win("3")])
        # Window "2" disappeared — "1" and "3" keep their order
        bar.update_windows([_win("3"), _win("1")])
        assert self._ids(bar) == ["1", "3"]

    def test_returning_window_with_new_id_appends_at_end(self, bar):
        bar.update_windows([_win("1"), _win("2")])
        # Window "1" disappeared and returned with new id "4" — goes to the end
        bar.update_windows([_win("2"), _win("4")])
        assert self._ids(bar) == ["2", "4"]

    def test_empty_list_clears_order_memory(self, bar):
        bar.update_windows([_win("1"), _win("2")])
        bar.update_windows([])
        # After clearing, new windows start fresh (don't inherit old positions)
        bar.update_windows([_win("5"), _win("6")])
        assert self._ids(bar) == ["5", "6"]


# ── Hover suppression on Desktop reappearance ───────────────────────────────────

@pytest.fixture
def parked_window(qapp):
    window = QWidget()
    window.resize(400, 300)
    window.show()
    yield window
    window.close()


@pytest.fixture
def bar_with_tiles(qapp, app_manager):
    apps = LiveCatalog(AppCatalog(tuple(App(name=f"App {i}", command="x") for i in range(3))))
    return TileBar(apps=apps, app_manager=app_manager)


class TestHoverSuppression:
    def test_hover_under_a_parked_cursor_ignored(self, bar_with_tiles, parked_window):
        bar = bar_with_tiles
        bar.move(1)
        pointer_at(parked_window, 100, 100)
        bar.suppress_hover_until_move()
        pointer_at(parked_window, 100, 100)
        bar._on_tile_hovered(2)
        bar._on_tile_hovered(0)
        assert bar._tile_index == 1

    def test_hover_honoured_after_cursor_moves(self, bar_with_tiles, parked_window):
        bar = bar_with_tiles
        bar.suppress_hover_until_move()
        pointer_at(parked_window, 100, 100)
        pointer_at(parked_window, 140, 100)
        bar._on_tile_hovered(2)
        assert bar._tile_index == 2
        assert bar.hover_gate.lets_through()

    def test_hover_works_normally_without_suppression(self, bar_with_tiles):
        bar = bar_with_tiles
        bar._on_tile_hovered(2)
        assert bar._tile_index == 2


# ── Move mode (TileReorderView) ─────────────────────────────────────────────────

class TestSwapAppTiles:
    def test_swap_reorders_catalog_and_follows_selection(self, bar_with_tiles):
        bar = bar_with_tiles
        names_before = [t._full_name for t in bar._tiles]   # App 0, App 1, App 2
        bar.swap_app_tiles(0, 1)
        assert [a.name for a in bar._apps] == ["App 1", "App 0", "App 2"]
        # The two widgets exchanged positions in the list.
        assert bar._tiles[0]._full_name == names_before[1]
        assert bar._tiles[1]._full_name == names_before[0]
        # Selection follows the moved tile to its new position.
        assert bar._tile_index == 1

    def test_swap_keeps_widgets_clickable_at_new_index(self, bar_with_tiles):
        bar = bar_with_tiles
        bar.swap_app_tiles(0, 2)
        # The tile now sitting at position 0 resolves its own current index.
        assert bar._display_index(bar._tiles[0]) == 0
        assert bar._display_index(bar._tiles[2]) == 2

    def test_app_tile_count_and_current_index(self, bar_with_tiles):
        bar = bar_with_tiles
        bar.move(2)
        assert bar.app_tile_count() == 3
        assert bar.current_app_index() == 2

    def test_out_of_range_swap_is_noop(self, bar_with_tiles):
        bar = bar_with_tiles
        bar.swap_app_tiles(0, 9)
        assert [a.name for a in bar._apps] == ["App 0", "App 1", "App 2"]


class TestSetAppColor:
    def test_recolours_catalog_and_tile(self, bar_with_tiles):
        bar = bar_with_tiles
        bar.set_app_color(1, "#ff0000")
        assert bar._apps[1].color == "#ff0000"
        assert bar._tiles[1]._color == "#ff0000"

    def test_current_app_color_reflects_focus(self, bar_with_tiles):
        bar = bar_with_tiles
        bar.move(2)
        bar.set_app_color(2, "#00ff00")
        assert bar.current_app_color() == "#00ff00"

    def test_out_of_range_is_noop(self, bar_with_tiles):
        bar = bar_with_tiles
        before = [a.color for a in bar._apps]
        bar.set_app_color(9, "#ff0000")
        assert [a.color for a in bar._apps] == before


class TestPinWindow:
    def test_appends_static_tile_for_pinned_app(self, bar_with_tiles):
        bar = bar_with_tiles
        before = len(bar._tiles)
        bar.update_windows([_win("100", "Foo")])
        bar.pin_window(App(name="Foo", command="foo"), window_id="100")
        assert len(bar._tiles) == before + 1
        assert bar._apps[-1].name == "Foo"
        assert bar._tiles[-1]._full_name == "Foo"

    def test_pinned_window_drops_out_of_dynamic_section(self, bar_with_tiles):
        bar = bar_with_tiles
        bar.update_windows([_win("100", "Foo")])
        assert len(bar._dynamic_tiles) == 1
        bar.pin_window(App(name="Foo", command="foo"), window_id="100")
        assert bar._dynamic_tiles == []

    def test_pinned_window_stays_suppressed_on_refresh(self, bar_with_tiles):
        bar = bar_with_tiles
        bar.update_windows([_win("100", "Foo")])
        bar.pin_window(App(name="Foo", command="foo"), window_id="100")
        # A later KWin refresh still reporting the open window must not bring its
        # dynamic tile back (identity may not match the pinned tile).
        bar.update_windows([_win("100", "Foo")])
        assert bar._dynamic_tiles == []

    def test_other_windows_still_get_dynamic_tiles(self, bar_with_tiles):
        bar = bar_with_tiles
        bar.update_windows([_win("100", "Foo"), _win("200", "Bar")])
        bar.pin_window(App(name="Foo", command="foo"), window_id="100")
        assert [wid for wid, _, _ in bar._dynamic_tiles] == ["200"]

    def test_focus_moves_to_new_tile(self, bar_with_tiles):
        bar = bar_with_tiles
        bar.update_windows([_win("100", "Foo")])
        bar.pin_window(App(name="Foo", command="foo"), window_id="100")
        assert bar.current_app_index() == len(bar._tiles) - 1

    def test_new_tile_marked_running_immediately(self, bar_with_tiles):
        bar = bar_with_tiles
        bar.update_windows([_win("100", "Foo")])
        bar.pin_window(App(name="Foo", command="foo"), window_id="100")
        assert bar._tiles[-1].status is AppStatus.RUNNING

    def test_window_for_resolves_open_window(self, bar_with_tiles):
        bar = bar_with_tiles
        bar.update_windows([_win("100", "Foo")])
        assert bar.window_for("100").title == "Foo"
        assert bar.window_for("nope") is None


class TestUnpinApp:
    def test_idle_app_tile_is_removed(self, bar_with_tiles):
        bar = bar_with_tiles
        before = len(bar._tiles)
        bar.unpin_app(1)
        assert len(bar._tiles) == before - 1
        assert [a.name for a in bar._apps] == ["App 0", "App 2"]

    def test_app_manager_untouched(self, bar_with_tiles, app_manager):
        """Process tracking keys on the app's own id, so unpinning a tile — which
        only changes tile position — must not terminate or re-key anything."""
        bar = bar_with_tiles
        bar.unpin_app(1)
        app_manager.terminate.assert_not_called()

    def test_out_of_range_is_noop(self, bar_with_tiles):
        bar = bar_with_tiles
        before = [a.name for a in bar._apps]
        bar.unpin_app(9)
        assert [a.name for a in bar._apps] == before

    def test_running_app_returns_to_dynamic_section(self, bar_with_tiles):
        bar = bar_with_tiles
        win = Window(id="100", title="Foo", pid=0, resource_class="foo")
        bar.update_windows([win])
        bar.pin_window(App(name="Foo", command="foo"), window_id="100")
        assert bar._dynamic_tiles == []            # suppressed while pinned
        bar.unpin_app(len(bar._tiles) - 1)         # unpin the just-added tile
        assert [wid for wid, _, _ in bar._dynamic_tiles] == ["100"]   # back as dynamic

    def test_unpinned_window_is_no_longer_suppressed(self, bar_with_tiles):
        bar = bar_with_tiles
        win = Window(id="100", title="Foo", pid=0, resource_class="foo")
        bar.update_windows([win])
        bar.pin_window(App(name="Foo", command="foo"), window_id="100")
        bar.unpin_app(len(bar._tiles) - 1)
        assert "100" not in bar._pinned_window_ids


# ── The [＋] add-app tile (§7.4) ────────────────────────────────────────────────

class TestAddTile:
    """The synthetic [＋] tile ends the pinned section: it is always present, the
    add-app picker opens on activation, and added apps land just before it."""

    def test_add_tile_always_present_and_last_in_pinned(self, bar_with_tiles):
        bar = bar_with_tiles
        # 3 app tiles + the [＋] tile = total 4 navigable positions, no windows.
        assert bar._total() == len(bar._tiles) + 1
        all_tiles = bar._all_tiles()
        assert isinstance(all_tiles[len(bar._tiles)], AddTile)

    def test_plus_takes_the_colour_of_the_dashed_border(self, qapp):
        from infrastructure.common.qt.ui import styles
        from infrastructure.common.qt.ui.theme import GLASS_THEME, SIMPLE_THEME
        styles.use(GLASS_THEME)
        try:
            tile = AddTile()
            image = tile._btn.icon().pixmap(64, 64).toImage()
            ink = [image.pixelColor(x, y) for x in range(64) for y in range(64)
                   if image.pixelColor(x, y).alpha() > 0]
            assert ink and all((c.red(), c.green(), c.blue()) == (255, 255, 255) for c in ink)
            assert max(c.alpha() for c in ink) == 110
        finally:
            styles.use(SIMPLE_THEME)

    def test_add_tile_present_even_when_catalog_empty(self, bar):
        # Empty catalog → the [＋] is the row's sole position (the start point).
        assert bar._total() == 1
        assert isinstance(bar._all_tiles()[0], AddTile)
        assert bar.current_context() == AddTileTarget()

    def test_navigation_reaches_add_tile_then_windows(self, bar_with_tiles):
        bar = bar_with_tiles
        bar.update_windows([_win("100", "Foo")])
        n = len(bar._tiles)
        bar._tile_index = n
        assert bar.current_context() == AddTileTarget()
        bar._tile_index = n + 1                       # past the [＋] → the window
        assert isinstance(bar.current_context(), WindowTarget)

    def test_activating_add_tile_emits_add_requested(self, bar_with_tiles):
        bar = bar_with_tiles
        requested = []
        activated = []
        bar.add_requested.connect(lambda: requested.append(1))
        bar.activated.connect(lambda ctx: activated.append(ctx))
        bar._tile_index = len(bar._tiles)             # focus the [＋]
        bar.select_current()
        assert requested == [1]
        assert activated == []                        # not a launch/restore

    def test_leaving_the_busy_add_tile_abandons_the_picker(self, bar_with_tiles):
        bar = bar_with_tiles
        abandoned = []
        bar.add_abandoned.connect(lambda: abandoned.append(1))
        bar._tile_index = len(bar._tiles)
        bar._render_tiles()
        bar.show_picker_on_its_way(True)
        bar._tile_index = 0
        bar._render_tiles()
        assert abandoned == [1]

    def test_leaving_the_calm_add_tile_abandons_nothing(self, bar_with_tiles):
        bar = bar_with_tiles
        abandoned = []
        bar.add_abandoned.connect(lambda: abandoned.append(1))
        bar._tile_index = len(bar._tiles)
        bar._render_tiles()
        bar._tile_index = 0
        bar._render_tiles()
        assert abandoned == []

    def test_activating_app_tile_still_emits_activated(self, bar_with_tiles):
        bar = bar_with_tiles
        activated = []
        bar.activated.connect(lambda ctx: activated.append(ctx))
        bar._tile_index = 0
        bar.select_current()
        assert len(activated) == 1 and isinstance(activated[0], AppTarget)

    def test_add_app_appends_before_add_tile_and_focuses_it(self, bar_with_tiles):
        bar = bar_with_tiles
        before = len(bar._tiles)
        bar.add_app(App(name="New", command="new"))
        assert len(bar._tiles) == before + 1
        assert bar._apps[-1].name == "New"
        assert bar.current_app_index() == len(bar._tiles) - 1
        # The [＋] is still the last position, after the new tile.
        assert isinstance(bar._all_tiles()[-1], AddTile)

    def test_cursor_and_kind_place_the_focus_across_the_whole_bar(self, bar_with_tiles):
        """tile_index alone cannot tell a window tile from no focus at all, and a
        caller that reads it as "before the target" walks away from the app tiles."""
        bar = bar_with_tiles
        bar.update_windows([_win("w1", "Other")])

        bar._tile_index = 0
        assert (bar.cursor_index(), bar.current_kind()) == (0, "app")

        bar._tile_index = len(bar._tiles)                  # the [＋]
        assert (bar.cursor_index(), bar.current_kind()) == (len(bar._tiles), "add")

        bar._tile_index = len(bar._tiles) + 1              # first window tile
        assert bar.current_kind() == "window"
        assert bar.current_is_app() is False

    def test_window_tiles_sit_to_the_right_of_the_app_tiles(self, bar_with_tiles):
        bar = bar_with_tiles
        bar.update_windows([_win("w1", "Other")])
        kinds = []
        for i in range(bar._total()):
            bar._tile_index = i
            kinds.append(bar.current_kind())
        assert kinds == ["app"] * len(bar._tiles) + ["add", "window"]

    def test_add_tile_has_no_management_context(self, bar_with_tiles):
        bar = bar_with_tiles
        bar._tile_index = len(bar._tiles)             # focus the [＋]
        assert bar.current_is_app() is False
        assert bar.current_app_color() is None


class TestLaunchedFromLibrary:
    def _bar(self, app_manager, now, ended=None):
        apps = LiveCatalog(AppCatalog(tuple(App(name=f"App {i}", command="x", id=f"app{i}") for i in range(2))))
        return TileBar(apps=apps, app_manager=app_manager, clock_ms=lambda: now[0],
                       on_launch_ended=(ended if ended is not None else []).append)

    def test_a_launched_game_counts_as_running_before_its_window_appears(self, qapp, app_manager):
        app_manager.is_running.return_value = False
        bar = self._bar(app_manager, [0])
        index = bar.show_launched(App(name="Portal", command="steam", id="steam_10"))
        assert bar.is_running(index)
        assert not bar.is_running(0)

    def test_a_launched_game_lands_after_the_add_tile_and_takes_the_focus(self, qapp, app_manager):
        bar = self._bar(app_manager, [0])
        index = bar.show_launched(App(name="Portal", command="steam", id="steam_10"))
        assert index == 2
        assert isinstance(bar._all_tiles()[2], AddTile)
        assert bar.current_context() == AppTarget(index=2, app_id="steam_10", name="Portal", pinned=False)
        assert bar.current_app_index() == 2

    def test_a_launched_game_tile_leaves_once_its_game_has_ended(self, qapp, app_manager):
        bar = self._bar(app_manager, [0])
        bar.show_launched(App(name="Portal", command="steam", id="steam_10"))
        app_manager.is_running.return_value = True
        bar.refresh_status()
        app_manager.is_running.return_value = False
        bar.refresh_status()
        assert len(bar._apps) == 2
        assert len(bar._tiles) == 2
        assert bar.current_is_add()

    def test_a_launched_game_is_marked_running_before_its_window_comes(self, qapp, app_manager):
        bar = self._bar(app_manager, [0])
        index = bar.show_launched(App(name="Portal", command="steam", args=("steam://rungameid/10",), id="steam_10"))
        bar.refresh_status()
        assert bar._tiles[index].status is AppStatus.RUNNING

    def test_a_steam_game_closed_while_in_front_still_leaves_and_hands_the_front_back(self, qapp, app_manager):
        ended = []
        bar = self._bar(app_manager, [0], ended)
        game = App(name="Portal", command="steam", args=("steam://rungameid/10",), id="steam_10")
        bar.show_launched(game)
        bar.update_windows([Window(id="g", title="Portal", pid=7, resource_class="steam_app_10")])
        bar.refresh_status()
        bar.update_windows([])
        bar.refresh_status()
        assert len(bar._apps) == 2
        assert ended == ["steam_10"]

    def test_a_game_that_never_started_leaves_after_the_patience(self, qapp, app_manager):
        now = [0]
        bar = self._bar(app_manager, now)
        bar.show_launched(App(name="Portal", command="steam", id="steam_10"))
        bar.refresh_status()
        assert len(bar._apps) == 3
        now[0] = 10**9
        bar.refresh_status()
        assert len(bar._apps) == 2

    def test_keeping_a_launched_game_moves_its_tile_among_the_favorites(self, qapp, app_manager):
        bar = self._bar(app_manager, [0])
        index = bar.show_launched(App(name="Portal", command="steam", id="steam_10"))
        tile = bar._tiles[index]
        bar.pin_launched(index, App(name="Portal", command="steam", id="steam_10"))
        assert bar._apps.pinned_count == 3
        assert bar._all_tiles().index(tile) == 2
        assert isinstance(bar._all_tiles()[3], AddTile)
        assert bar.current_context() == AppTarget(index=2, app_id="steam_10", name="Portal")

    def test_a_new_favorite_is_seated_before_the_add_tile_even_with_a_launched_game(self, qapp, app_manager):
        bar = self._bar(app_manager, [0])
        bar.show_launched(App(name="Portal", command="steam", id="steam_10"))
        bar.add_app(App(name="Kodi", command="kodi", id="kodi"))
        names = [getattr(tile, "_full_name", "+") for tile in bar._all_tiles()]
        assert names == ["App 0", "App 1", "Kodi", "+", "Portal"]


# ── Library badge on Favorites ─────────────────────────────────────────────────

class TestLibraryBadge:
    def test_only_a_library_game_shows_the_badge_of_its_library(self, qapp, app_manager):
        games = (App(name="Celeste", command="steam", args=("steam://rungameid/1",)),
                 App(name="The Witcher", command="lutris", args=("lutris:rungameid/1",)),
                 App(name="Firefox", command="firefox"))
        bar = TileBar(apps=LiveCatalog(AppCatalog(games)), app_manager=app_manager)
        assert [tile._origin_badge is not None for tile in bar._tiles] == [True, True, False]


_STEAM_GAME = App(name="Portal", command="steam", args=("steam://rungameid/10",), id="steam_10")
_PLAIN_APP = App(name="Player", command="player", id="player")


class TestStarting:
    def _bar(self, app_manager, app, now=None, processes=ProcessTree()):
        now = now if now is not None else [0]
        app_manager.running_pid.return_value = None
        return TileBar(apps=LiveCatalog(AppCatalog((app,))), app_manager=app_manager,
                       processes=processes, clock_ms=lambda: now[0])

    def _status_after_refresh(self, bar):
        bar.refresh_status()
        return bar._tiles[0].status

    def test_an_app_is_starting_until_its_window_comes(self, qapp, app_manager):
        app_manager.is_running.return_value = True
        bar = self._bar(app_manager, _PLAIN_APP)
        bar.set_static_starting(0)
        assert self._status_after_refresh(bar) is AppStatus.STARTING
        bar.update_windows([Window(id="p", title="Player", pid=7, resource_class="player")])
        assert self._status_after_refresh(bar) is AppStatus.RUNNING

    def test_a_window_of_an_unknown_class_counts_when_the_app_owns_its_process(self, qapp, app_manager):
        app_manager.is_running.return_value = True
        bar = self._bar(app_manager, _PLAIN_APP, processes=ProcessTree(parent_of={7: 5}.get))
        app_manager.running_pid.return_value = 5
        bar.set_static_starting(0)
        bar.update_windows([Window(id="p", title="?", pid=7, resource_class="python3")])
        assert self._status_after_refresh(bar) is AppStatus.RUNNING

    def test_a_steam_window_is_not_yet_the_game_steam_is_starting(self, qapp, app_manager):
        app_manager.is_running.return_value = True
        bar = self._bar(app_manager, _STEAM_GAME)
        app_manager.running_pid.return_value = 5
        bar.set_static_starting(0)
        bar.update_windows([Window(id="s", title="Steam", pid=5, resource_class="steam")])
        assert self._status_after_refresh(bar) is AppStatus.STARTING

    def test_a_steam_game_is_still_starting_after_its_forwarder_has_exited(self, qapp, app_manager):
        bar = self._bar(app_manager, _STEAM_GAME)
        bar.set_static_starting(0)
        assert self._status_after_refresh(bar) is AppStatus.STARTING

    def test_an_app_that_died_before_its_window_is_idle(self, qapp, app_manager):
        bar = self._bar(app_manager, _PLAIN_APP)
        bar.set_static_starting(0)
        assert self._status_after_refresh(bar) is AppStatus.IDLE

    def test_an_app_that_never_shows_a_window_counts_as_running_after_the_patience(self, qapp, app_manager):
        now = [0]
        app_manager.is_running.return_value = True
        bar = self._bar(app_manager, _PLAIN_APP, now)
        bar.set_static_starting(0)
        now[0] = 10**9
        assert self._status_after_refresh(bar) is AppStatus.RUNNING

    def test_an_app_without_windows_that_was_not_just_launched_is_running(self, qapp, app_manager):
        app_manager.is_running.return_value = True
        bar = self._bar(app_manager, _PLAIN_APP)
        assert self._status_after_refresh(bar) is AppStatus.RUNNING

    def test_an_app_closed_while_starting_is_closing_and_then_idle(self, qapp, app_manager):
        app_manager.is_running.return_value = True
        bar = self._bar(app_manager, _PLAIN_APP)
        bar.set_static_starting(0)
        bar.set_static_closing(0)
        assert self._status_after_refresh(bar) is AppStatus.CLOSING
        app_manager.is_running.return_value = False
        assert self._status_after_refresh(bar) is AppStatus.IDLE

    def test_a_game_kept_while_starting_is_still_starting(self, qapp, app_manager):
        bar = self._bar(app_manager, _PLAIN_APP)
        index = bar.show_launched(_STEAM_GAME)
        bar.set_static_starting(index)
        bar.pin_launched(index, replace(_STEAM_GAME, id="portal"))
        bar.refresh_status()
        assert bar._tiles[1].status is AppStatus.STARTING
