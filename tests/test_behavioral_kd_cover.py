import pytest

from tests.behavioral.harness import requirements
from tests.behavioral.harness.kd_cover import (
    cover_in_hyprland_layers, cover_in_kds_state, cover_in_window_order,
)
from tests.behavioral.harness.requirements import Requirement

KD_PID = 2153


def _surface(pid: int = KD_PID) -> dict:
    return {'x': 0, 'y': 0, 'w': 2560, 'h': 1440, 'namespace': 'window', 'pid': pid}


def _layers(**levels: list[dict]) -> dict:
    named = {'bottom': '1', 'top': '2', 'overlay': '3'}
    empty = {level: [] for level in '0123'}
    return {'Virtual-1': {'levels': empty | {named[name]: s for name, s in levels.items()}}}


def _kd_state(*, visible=False, mapped=True, sunk=False) -> dict:
    return {'desktop_visible': visible, 'desktop_mapped': mapped, 'desktop_sunk': sunk}


class TestCoverInHyprlandLayers:
    def test_a_desktop_above_the_windows_covers_the_game(self):
        assert '2560×1440' in cover_in_hyprland_layers(_layers(top=[_surface()]), KD_PID)

    def test_a_desktop_below_the_windows_does_not(self):
        layers = _layers(bottom=[_surface()], overlay=[_surface()])
        assert cover_in_hyprland_layers(layers, KD_PID) is None

    def test_another_programs_bar_is_not_kd(self):
        assert cover_in_hyprland_layers(_layers(top=[_surface(pid=7)]), KD_PID) is None


class TestCoverInKdsState:
    @pytest.mark.parametrize('cedes_by_sinking', [True, False])
    def test_a_desktop_in_front_covers_the_game(self, cedes_by_sinking):
        assert cover_in_kds_state(_kd_state(visible=True), cedes_by_sinking)

    def test_a_desktop_that_should_have_sunk_covers_the_game(self):
        assert cover_in_kds_state(_kd_state(), cedes_by_sinking=True)

    def test_a_sunk_desktop_does_not(self):
        assert cover_in_kds_state(_kd_state(sunk=True), cedes_by_sinking=True) is None

    def test_a_fullscreen_game_covers_a_mapped_desktop_elsewhere(self):
        assert cover_in_kds_state(_kd_state(), cedes_by_sinking=False) is None


def _window(title: str, pid: int = 7, *, covers_screen=True, minimized=False,
            an_apps_own=True) -> dict:
    return {'title': title, 'pid': pid, 'covers_screen': covers_screen, 'minimized': minimized,
            'an_apps_own': an_apps_own}


class TestCoverInWindowOrder:
    DESKTOP = _window('Kasual Desktop', KD_PID)
    MENU = _window('Kasual Overlay', KD_PID)
    GAME = _window('Fake Game')

    def test_a_desktop_above_the_game_covers_it(self):
        assert cover_in_window_order([self.MENU, self.DESKTOP, self.GAME], KD_PID)

    def test_a_menu_above_the_game_does_not(self):
        assert cover_in_window_order([self.MENU, self.GAME, self.DESKTOP], KD_PID) is None

    def test_a_hidden_desktop_does_not(self):
        assert cover_in_window_order([self.MENU, self.GAME], KD_PID) is None

    @pytest.mark.parametrize('not_a_game', [
        _window('small', covers_screen=False), _window('put away', minimized=True),
        _window('shell layer', an_apps_own=False)])
    def test_a_window_that_shows_no_game_does_not_excuse_the_desktop(self, not_a_game):
        assert cover_in_window_order([not_a_game, self.DESKTOP, self.GAME], KD_PID)


class TestRequirementsThatDoNotApply:
    def test_they_are_neither_verified_nor_reported(self, capsys):
        elsewhere = Requirement('GNOME matters', lambda _kd: False, applies=lambda: False)
        requirements.check((elsewhere,), kd=None)
        assert 'GNOME matters' not in capsys.readouterr().out
