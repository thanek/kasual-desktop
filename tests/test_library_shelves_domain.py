from unittest.mock import MagicMock

from domain.catalog.app_status import AppStatus
from domain.catalog.app import App
from domain.catalog.catalog import AppCatalog
from domain.catalog.launch_watch import LaunchWatch
from domain.catalog.library_games import LibraryGames
from domain.catalog.live_catalog import LiveCatalog
from domain.catalog.target import AddTileTarget, AppTarget, LibraryTarget, WindowTarget, target_at_index
from domain.catalog.window import Window
from domain.menu.entry import CLOSE, FAVORITE, LAUNCH, RESTORE, SEPARATOR
from domain.menu.tile import compose_tile_menu, library_menu
from domain.navigation import hints
from domain.navigation.bar_views import PageSpot
from domain.navigation.focus_navigator import FocusNavigator
from domain.navigation.shelf_grid import grid_step
from domain.provisioning.candidate import CandidateApp
from domain.shared.feedback import Cue

_FAVORITES = (App(name="Steam", command="steam", id="steam"),
              App(name="Firefox", command="firefox", id="firefox"))


def _game(app_id="10", name="Portal"):
    return CandidateApp(key=f"steam_{app_id}",
                        app=App(name=name, command="steam", args=(f"steam://rungameid/{app_id}",)),
                        order=0, default_selected=False)


def _live(*apps):
    return LiveCatalog(AppCatalog(apps or _FAVORITES))


class TestLiveCatalog:
    def test_a_launched_game_follows_the_favorites_without_joining_them(self):
        apps = _live()
        index = apps.launch(App(name="Portal", command="steam", id="steam_10"))
        assert index == 2
        assert [app.id for app in apps] == ["steam", "firefox", "steam_10"]
        assert apps.pinned_count == 2
        assert len(apps.catalog) == 2
        assert not apps.is_pinned(index)

    def test_pinning_a_new_favorite_keeps_it_ahead_of_launched_games(self):
        apps = _live()
        apps.launch(App(name="Portal", command="steam", id="steam_10"))
        apps.append(App(name="Kodi", command="kodi", id="kodi"))
        assert [app.id for app in apps] == ["steam", "firefox", "kodi", "steam_10"]

    def test_a_launched_game_kept_among_favorites_becomes_the_last_favorite(self):
        apps = _live()
        apps.launch(App(name="Doom", command="steam", id="steam_20"))
        index = apps.launch(App(name="Portal", command="steam", id="steam_10"))
        assert apps.pin_launched(index, App(name="Portal", command="steam", id="steam_10")) == 2
        assert [app.id for app in apps] == ["steam", "firefox", "steam_10", "steam_20"]
        assert apps.pinned_count == 3

    def test_removing_a_launched_game_leaves_the_favorites_alone(self):
        apps = _live()
        index = apps.launch(App(name="Portal", command="steam", id="steam_10"))
        apps.remove(index)
        assert [app.id for app in apps] == ["steam", "firefox"]


class TestTargetLayout:
    _WINDOWS = [Window(id="w1", title="Other", pid=0)]

    def _target(self, index):
        apps = _live()
        apps.launch(App(name="Portal", command="steam", id="steam_10"))
        return target_at_index(index, apps, self._WINDOWS, lambda _pid: "click", apps.pinned_count)

    def test_launched_games_sit_between_the_add_tile_and_the_windows(self):
        assert self._target(1) == AppTarget(index=1, app_id="firefox", name="Firefox")
        assert self._target(2) == AddTileTarget()
        assert self._target(3) == AppTarget(index=2, app_id="steam_10", name="Portal", pinned=False)
        assert isinstance(self._target(4), WindowTarget)
        assert self._target(5) is None


class TestMenus:
    def test_a_library_game_offers_launching_and_adding_to_favorites(self):
        target = LibraryTarget(_game(), favorite=False)
        assert [item.action for item in library_menu(target)] == [LAUNCH, FAVORITE]

    def test_a_favorite_library_game_offers_only_launching(self):
        target = LibraryTarget(_game(), favorite=True)
        assert [item.action for item in library_menu(target)] == [LAUNCH]

    def test_a_running_library_game_offers_restoring_closing_and_adding_to_favorites(self):
        target = LibraryTarget(_game(), favorite=False, running=True)
        assert [item.action for item in library_menu(target)] == [RESTORE, CLOSE, FAVORITE]

    def test_a_running_favorite_library_game_offers_restoring_and_closing(self):
        target = LibraryTarget(_game(), favorite=True, running=True)
        assert [item.action for item in library_menu(target)] == [RESTORE, CLOSE]

    def test_a_launched_game_tile_can_only_be_kept_among_favorites(self):
        target = AppTarget(index=2, app_id="steam_10", name="Portal", pinned=False)
        assert [item.action for item in compose_tile_menu(target, is_running=True)] == \
            [RESTORE, CLOSE, SEPARATOR, FAVORITE]


class TestGridStep:
    def test_left_and_right_stay_within_the_row(self):
        assert grid_step(3, 10, 4, "left") == 3 - 1
        assert grid_step(4, 10, 4, "left") == 4
        assert grid_step(7, 10, 4, "right") == 7
        assert grid_step(9, 10, 4, "right") == 9

    def test_up_from_the_first_row_leaves_the_grid(self):
        assert grid_step(2, 10, 4, "up") is None
        assert grid_step(6, 10, 4, "up") == 2

    def test_down_into_a_short_last_row_clamps_to_its_last_tile(self):
        assert grid_step(7, 10, 4, "down") == 9

    def test_down_from_the_last_row_leaves_the_grid(self):
        assert grid_step(8, 10, 4, "down") is None


class TestLaunchWatch:
    def test_a_game_seen_running_has_ended_once_it_stops(self):
        watch = LaunchWatch(patience_ms=1000)
        watch.started("steam_10", now_ms=0)
        assert not watch.has_ended("steam_10", running=False, now_ms=10)
        assert not watch.has_ended("steam_10", running=True, now_ms=20)
        assert watch.has_ended("steam_10", running=False, now_ms=30)

    def test_a_game_that_never_came_has_ended_after_the_patience(self):
        watch = LaunchWatch(patience_ms=1000)
        watch.started("steam_10", now_ms=0)
        assert not watch.has_ended("steam_10", running=False, now_ms=999)
        assert watch.has_ended("steam_10", running=False, now_ms=1000)


class _Favorites:
    def __init__(self, apps):
        self.apps = apps
        self.added = []
        self.kept = []
        self.running = set()

    def is_running(self, index):
        return index in self.running

    def status(self, index):
        return AppStatus.RUNNING if self.is_running(index) else AppStatus.IDLE

    def show_launched(self, app):
        return self.apps.launch(app)

    def pin_launched(self, index, app):
        self.kept.append(index)
        self.apps.pin_launched(index, app)

    def add_app(self, app):
        self.added.append(app)
        self.apps.append(app)


def _library(apps, pin=lambda game: game.app):
    favorites = _Favorites(apps)
    activated = []
    feedback = MagicMock()
    library = LibraryGames(apps, favorites, pin=pin, activate=activated.append,
                           close=lambda target: favorites.closed.append(target), feedback=feedback)
    favorites.closed = []
    return library, favorites, activated, feedback


class TestLibraryGames:
    def test_playing_a_game_outside_the_favorites_shows_it_as_launched(self):
        apps = _live()
        library, _, activated, _ = _library(apps)
        library.play(_game())
        assert apps[2].id == "steam_10"
        assert activated == [AppTarget(index=2, app_id="steam_10", name="Portal", is_game=False, pinned=False)]

    def test_playing_a_favorite_game_activates_its_favorite_tile(self):
        game = _game()
        apps = _live(*_FAVORITES, game.app)
        library, _, activated, _ = _library(apps)
        library.play(game)
        assert len(apps) == 3
        assert activated[0].index == 2 and activated[0].pinned

    def test_playing_a_running_launched_game_again_does_not_duplicate_it(self):
        apps = _live()
        library, _, activated, _ = _library(apps)
        library.play(_game())
        library.play(_game())
        assert len(apps) == 3
        assert activated[0] == activated[1]

    def test_adding_to_favorites_pins_a_game_that_is_not_running(self):
        apps = _live()
        library, favorites, _, feedback = _library(apps)
        library.add_to_favorites(_game())
        assert [app.name for app in favorites.added] == ["Portal"]
        assert library.target(_game()).favorite
        feedback.play.assert_called_with(Cue.SELECT)

    def test_adding_a_launched_game_to_favorites_keeps_its_tile(self):
        apps = _live()
        library, favorites, _, _ = _library(apps)
        library.play(_game())
        library.keep_launched(AppTarget(index=2, app_id="steam_10", name="Portal", pinned=False))
        assert favorites.kept == [2] and favorites.added == []
        assert apps.pinned_count == 3

    def test_a_failed_pin_sounds_the_refusal(self):
        apps = _live()
        library, favorites, _, feedback = _library(apps, pin=lambda _game: None)
        library.add_to_favorites(_game())
        assert favorites.added == []
        feedback.play.assert_called_with(Cue.EXIT)


class _Shelves:
    def __init__(self, sizes, columns=4):
        self._sizes = sizes
        self.columns = columns
        self.cursors = [0] * len(sizes)
        self.focused = None
        self.selected = []

    @property
    def count(self):
        return len(self._sizes)

    def size(self, shelf):
        return self._sizes[shelf]

    def cursor(self, shelf):
        return self.cursors[shelf]

    def set_cursor(self, shelf, index):
        self.cursors[shelf] = index

    def set_focused(self, shelf):
        self.focused = shelf

    def select(self, shelf):
        self.selected.append(shelf)


class _Page:
    def __init__(self):
        self.scrolled = []
        self.spot = None
        self.asked = []

    def scroll(self, direction):
        self.scrolled.append(direction)

    def spot_in_sight(self, focused_shelf):
        self.asked.append(focused_shelf)
        return self.spot


def _navigator(sizes=(10, 3), page=None):
    tilebar = MagicMock()
    tilebar.move.return_value = True
    tilebar.current_is_add.return_value = False
    topbar = MagicMock()
    topbar.count = 3
    topbar.default_index = 0
    topbar.has_menu_at.return_value = False
    shelves = _Shelves(list(sizes))
    shelf_menu = MagicMock()
    hint_bar = MagicMock()
    nav = FocusNavigator(tilebar, topbar, on_tile_menu=MagicMock(), feedback=MagicMock(),
                         gamepad=MagicMock(), hint_bar=hint_bar,
                         shelves=shelves, on_shelf_menu=shelf_menu, page=page)
    return nav, shelves, shelf_menu, hint_bar


class TestShelfNavigation:
    def test_down_from_the_favorites_enters_the_first_library(self):
        nav, shelves, _, hint_bar = _navigator()
        nav.handle_pad("down")
        assert nav.shelf == 0
        assert shelves.focused == 0
        hint_bar.show_hints.assert_called_with(hints.LIBRARY)

    def test_the_bumpers_jump_between_libraries_and_back_to_the_favorites(self):
        nav, *_ = _navigator()
        nav.handle_pad("section_next")
        nav.handle_pad("section_next")
        assert nav.shelf == 1
        nav.handle_pad("section_next")
        assert nav.shelf == 1
        nav.handle_pad("section_prev")
        nav.handle_pad("section_prev")
        assert nav.in_tiles

    def test_the_cursor_walks_the_grid_and_falls_through_to_the_next_library(self):
        nav, shelves, *_ = _navigator()
        nav.handle_pad("down")
        nav.handle_pad("right")
        nav.handle_pad("down")
        assert shelves.cursors[0] == 5
        nav.handle_pad("down")
        nav.handle_pad("down")
        assert nav.shelf == 1

    def test_up_from_the_first_row_goes_back_a_section(self):
        nav, *_ = _navigator()
        nav.handle_pad("down")
        nav.handle_pad("section_next")
        nav.handle_pad("up")
        assert nav.shelf == 0
        nav.handle_pad("up")
        assert nav.in_tiles

    def test_a_launches_and_y_opens_the_menu_of_the_focused_game(self):
        nav, shelves, shelf_menu, _ = _navigator()
        nav.handle_pad("section_next")
        nav.handle_pad("select")
        nav.handle_pad("actions")
        assert shelves.selected == [0]
        shelf_menu.assert_called_once_with(0)

    def test_b_returns_to_the_favorites(self):
        nav, *_ = _navigator()
        nav.handle_pad("down")
        nav.handle_pad("cancel")
        assert nav.in_tiles

    def test_the_favorites_advertise_the_libraries_below(self):
        nav, _, _, hint_bar = _navigator()
        nav.render()
        hint_bar.show_hints.assert_called_with(hints.with_shelves_below(hints.TILES))

    def test_without_libraries_the_favorites_keep_their_hints(self):
        nav, _, _, hint_bar = _navigator(sizes=())
        nav.handle_pad("down")
        nav.render()
        assert nav.in_tiles
        hint_bar.show_hints.assert_called_with(hints.TILES)

    def test_a_library_that_disappeared_hands_the_focus_back_to_the_favorites(self):
        nav, shelves, *_ = _navigator()
        nav.handle_pad("section_next")
        nav.handle_pad("section_next")
        shelves._sizes = [10]
        shelves.focused = None
        nav.follow_focused_shelf()
        assert nav.in_tiles

    def test_the_focus_follows_its_library_to_a_new_place(self):
        nav, shelves, *_ = _navigator()
        nav.handle_pad("down")
        shelves.focused = 1
        nav.follow_focused_shelf()
        assert nav.shelf == 1


class TestRunningLibraryGames:
    def test_a_game_is_running_while_its_launched_instance_runs(self):
        apps = _live()
        library, favorites, _, _ = _library(apps)
        assert not library.is_running(_game())
        assert library.status(_game()) is AppStatus.IDLE
        library.play(_game())
        favorites.running.add(2)
        assert library.is_running(_game())
        assert library.status(_game()) is AppStatus.RUNNING
        assert library.target(_game()).running

    def test_a_game_is_running_while_its_favorite_tile_runs(self):
        game = _game()
        apps = _live(*_FAVORITES, game.app)
        library, favorites, _, _ = _library(apps)
        favorites.running.add(2)
        assert library.target(game).running

    def test_closing_a_game_closes_its_running_instance(self):
        apps = _live()
        library, favorites, _, _ = _library(apps)
        library.play(_game())
        library.close(_game())
        assert favorites.closed == [AppTarget(index=2, app_id="steam_10", name="Portal", is_game=False, pinned=False)]

    def test_closing_a_game_that_was_never_started_does_nothing(self):
        library, favorites, _, _ = _library(_live())
        library.close(_game())
        assert favorites.closed == []


class TestRightStickScrolling:
    def test_the_right_stick_scrolls_the_page_without_moving_a_visible_focus(self):
        page = _Page()
        nav, *_ = _navigator(page=page)
        nav.handle_pad("scroll_down")
        nav.handle_pad("scroll_up")
        assert page.scrolled == [+1, -1]
        assert page.asked == [None, None]
        assert nav.in_tiles

    def test_a_focus_scrolled_out_of_sight_lands_on_the_tile_the_page_shows(self):
        page = _Page()
        nav, shelves, _, hint_bar = _navigator(page=page)
        page.spot = PageSpot(1, 2)
        nav.handle_pad("scroll_down")
        assert nav.shelf == 1 and shelves.cursors[1] == 2 and shelves.focused == 1
        hint_bar.show_hints.assert_called_with(hints.LIBRARY)

    def test_scrolling_back_up_returns_the_focus_to_the_favorites(self):
        page = _Page()
        nav, *_ = _navigator(page=page)
        nav.handle_pad("down")
        page.spot = PageSpot(None)
        nav.handle_pad("scroll_up")
        assert page.asked == [0]
        assert nav.in_tiles

    def test_the_top_bar_keeps_its_focus_while_the_page_scrolls(self):
        page = _Page()
        nav, *_ = _navigator(page=page)
        nav.handle_pad("up")
        page.spot = PageSpot(0, 0)
        nav.handle_pad("scroll_down")
        assert page.scrolled == [+1] and page.asked == []
        assert nav.topbar_index is not None

    def test_without_a_scrolling_page_the_stick_is_ignored(self):
        nav, *_ = _navigator()
        nav.handle_pad("scroll_down")
        assert nav.in_tiles
