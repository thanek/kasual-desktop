"""Tests for TileMenuDispatcher — routing a tile-menu pick to the right
coordinator (pure domain)."""

from domain.catalog.app import App
from domain.catalog.target import AppTarget, LibraryTarget, WindowTarget
from domain.lifecycle.prompts import LocalizedPrompts
from domain.menu.dispatcher import TileMenuDispatcher
from domain.menu.entry import CLOSE, FAVORITE, LAUNCH, MOVE, PIN, RESTORE, SETTINGS, UNPIN
from domain.menu.item import MenuItem
from domain.provisioning.candidate import CandidateApp


class FakeMover:
    def __init__(self):
        self.started = 0

    def start(self):
        self.started += 1


class FakePinner:
    def __init__(self):
        self.pinned = []
        self.unpinned = []

    def pin(self, window_id):
        self.pinned.append(window_id)

    def unpin(self, index):
        self.unpinned.append(index)


class FakeLibrary:
    def __init__(self):
        self.played = []
        self.favored = []
        self.kept = []
        self.closed = []

    def play(self, game):
        self.played.append(game)

    def add_to_favorites(self, game):
        self.favored.append(game)

    def keep_launched(self, target):
        self.kept.append(target)

    def close(self, game):
        self.closed.append(game)


class Recorder:
    def __init__(self):
        self.lifecycle = []
        self.settings = 0
        self.confirms = []

    def dispatch_lifecycle(self, item):
        self.lifecycle.append(item)

    def show_settings(self):
        self.settings += 1

    def confirm(self, question, on_confirmed):
        self.confirms.append((question, on_confirmed))


def _dispatcher():
    rec = Recorder()
    mover = FakeMover()
    pinner = FakePinner()
    library = FakeLibrary()
    dispatcher = TileMenuDispatcher(
        dispatch_lifecycle=rec.dispatch_lifecycle,
        mover=mover,
        pinner=pinner,
        show_settings=rec.show_settings,
        confirm=rec.confirm,
        prompts=LocalizedPrompts(),
        library=library,
    )
    dispatcher.fake_library = library
    return dispatcher, rec, mover, pinner


def _app_target(index=2, name="Konsole"):
    return AppTarget(index=index, app_id="konsole", name=name)


class TestManagementRouting:
    def test_move_starts_the_mover(self):
        dispatcher, _, mover, _ = _dispatcher()
        dispatcher.dispatch(MenuItem(label="Move", action=MOVE))
        assert mover.started == 1

    def test_settings_opens_the_modal(self):
        dispatcher, rec, _, _ = _dispatcher()
        dispatcher.dispatch(MenuItem(label="Settings", action=SETTINGS))
        assert rec.settings == 1

    def test_pin_forwards_the_window_id(self):
        dispatcher, _, _, pinner = _dispatcher()
        target = WindowTarget(window_id="w1", name="Firefox", pid=7)
        dispatcher.dispatch(MenuItem(label="Pin", action=PIN, target=target))
        assert pinner.pinned == ["w1"]


class TestLifecycleRouting:
    def test_launch_and_close_go_to_the_lifecycle(self):
        dispatcher, rec, mover, pinner = _dispatcher()
        launch = MenuItem(label="Launch", action=LAUNCH, target=_app_target())
        close = MenuItem(label="Close", action=CLOSE, target=_app_target())
        dispatcher.dispatch(launch)
        dispatcher.dispatch(close)
        assert rec.lifecycle == [launch, close]
        assert mover.started == 0 and not pinner.pinned and not pinner.unpinned


class TestUnpinConfirmation:
    def test_unpin_asks_first(self):
        dispatcher, rec, _, pinner = _dispatcher()
        dispatcher.dispatch(MenuItem(label="Unpin", action=UNPIN, target=_app_target()))
        assert len(rec.confirms) == 1
        assert "Konsole" in rec.confirms[0][0]
        assert pinner.unpinned == []

    def test_confirming_unpins_the_captured_index(self):
        dispatcher, rec, _, pinner = _dispatcher()
        dispatcher.dispatch(
            MenuItem(label="Unpin", action=UNPIN, target=_app_target(index=3)))
        _, on_confirmed = rec.confirms[0]
        on_confirmed()
        assert pinner.unpinned == [3]


def _library_target(favorite=False):
    game = CandidateApp(key="steam_10", app=App(name="Portal", command="steam"),
                        order=0, default_selected=False)
    return LibraryTarget(game, favorite=favorite)


class TestLibraryRouting:
    def test_launching_a_library_game_plays_it_rather_than_a_favorite(self):
        dispatcher, rec, _, _ = _dispatcher()
        target = _library_target()
        dispatcher.dispatch(MenuItem(label="Launch", action=LAUNCH, target=target))
        assert dispatcher.fake_library.played == [target.game]
        assert rec.lifecycle == []

    def test_adding_a_library_game_to_favorites_pins_its_game(self):
        dispatcher, _, _, _ = _dispatcher()
        target = _library_target()
        dispatcher.dispatch(MenuItem(label="Add", action=FAVORITE, target=target))
        assert dispatcher.fake_library.favored == [target.game]

    def test_closing_a_library_game_closes_its_running_instance(self):
        dispatcher, rec, _, _ = _dispatcher()
        target = _library_target()
        dispatcher.dispatch(MenuItem(label="Close", action=CLOSE, target=target))
        assert dispatcher.fake_library.closed == [target.game]
        assert rec.lifecycle == []

    def test_restoring_a_library_game_brings_back_its_running_instance(self):
        dispatcher, _, _, _ = _dispatcher()
        target = _library_target()
        dispatcher.dispatch(MenuItem(label="Restore", action=RESTORE, target=target))
        assert dispatcher.fake_library.played == [target.game]

    def test_adding_a_launched_game_to_favorites_keeps_its_tile(self):
        dispatcher, _, _, _ = _dispatcher()
        target = AppTarget(index=4, app_id="steam_10", name="Portal", pinned=False)
        dispatcher.dispatch(MenuItem(label="Add", action=FAVORITE, target=target))
        assert dispatcher.fake_library.kept == [target]
