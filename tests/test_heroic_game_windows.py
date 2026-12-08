from unittest.mock import MagicMock

from domain.catalog.app import App
from domain.catalog.catalog import AppCatalog
from domain.catalog.live_catalog import LiveCatalog
from domain.catalog.window import Window
from domain.catalog.window_rules import ProcessTree, belongs_to_app
from domain.lifecycle.window_arranger import WindowArranger
from infrastructure.common.qt.desktop.tile_bar import TileBar

_HEROIC_PID = 100
_UMU_RUN, _BWRAP, _GAME, _SYSTEMD_USER = 200, 250, 300, 50
_PARENTS = {_GAME: _BWRAP, _BWRAP: _UMU_RUN, _UMU_RUN: _SYSTEMD_USER, _SYSTEMD_USER: 1, 900: 1}
_GROUPS = {_UMU_RUN: _HEROIC_PID}
_STYX = App(name="Styx", command="heroic", id="heroic_styx",
            args=("--no-gui", "heroic://launch?appName=styx&runner=legendary"))
_GAME_WINDOW = Window(id="g", title="Styx", pid=_GAME, resource_class="styx.exe")
_OTHER_WINDOW = Window(id="o", title="Brave", pid=900, resource_class="brave")


_PROCESSES = ProcessTree(parent_of=_PARENTS.get, group_of=lambda pid: _GROUPS.get(pid, pid))


class TestBelongsToApp:
    def test_a_game_reparented_away_from_heroic_still_belongs_through_its_launcher_group(self):
        assert belongs_to_app(_GAME_WINDOW, _STYX, _HEROIC_PID, _PROCESSES)

    def test_a_window_spawned_right_under_heroic_belongs_to_its_game(self):
        processes = ProcessTree(parent_of={_GAME: _HEROIC_PID, _HEROIC_PID: 1}.get)
        assert belongs_to_app(_GAME_WINDOW, _STYX, _HEROIC_PID, processes)

    def test_an_unrelated_window_does_not(self):
        assert not belongs_to_app(_OTHER_WINDOW, _STYX, _HEROIC_PID, _PROCESSES)

    def test_without_a_running_heroic_nothing_can_be_attributed(self):
        assert not belongs_to_app(_GAME_WINDOW, _STYX, None, _PROCESSES)

    def test_ancestry_counts_only_for_games_without_a_known_window(self):
        browser = App(name="Brave", command="brave", id="brave")
        assert not belongs_to_app(_GAME_WINDOW, browser, _HEROIC_PID, _PROCESSES)


def _app_manager():
    manager = MagicMock()
    manager.running_pid.side_effect = lambda app_id: _HEROIC_PID if app_id == "heroic_styx" else None
    manager.is_running.side_effect = lambda app_id: app_id == "heroic_styx"
    manager.all_running_pids.return_value = [_HEROIC_PID]
    manager.running_app_ids.return_value = ["heroic_styx"]
    return manager


def test_restoring_a_heroic_game_activates_the_game_window_not_heroic():
    wm = MagicMock()
    wm.cached_windows.return_value = [_GAME_WINDOW, _OTHER_WINDOW]
    WindowArranger(wm, _app_manager(), _PROCESSES).raise_app(_STYX)
    wm.activate_window.assert_called_once_with("g")
    wm.activate_windows_for_pids.assert_not_called()


def test_a_heroic_game_window_gets_no_tile_of_its_own(qapp):
    apps = LiveCatalog(AppCatalog(()))
    bar = TileBar(apps=apps, app_manager=_app_manager(), processes=_PROCESSES)
    bar.show_launched(_STYX)
    bar.update_windows([_GAME_WINDOW, _OTHER_WINDOW])
    assert [window_id for window_id, _, _ in bar._dynamic_tiles] == ["o"]
