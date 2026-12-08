from domain.catalog.app import App
from domain.input.steam_input import steam_input_launch_env


def test_a_game_started_outside_steam_tells_proton_to_skip_the_steam_input_pad():
    styx = App(name="Styx", command="heroic", args=("--no-gui", "heroic://launch?appName=x"), categories=("Game",))
    assert steam_input_launch_env(styx) == {"PROTON_NO_STEAMINPUT": "1"}


def test_a_steam_game_keeps_steam_input():
    portal = App(name="Portal", command="steam", args=("steam://rungameid/400",), categories=("Game",))
    assert steam_input_launch_env(portal) == {}


def test_an_app_that_is_not_a_game_is_left_alone():
    assert steam_input_launch_env(App(name="Files", command="files")) == {}
