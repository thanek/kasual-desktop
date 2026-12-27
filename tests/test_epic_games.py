from dataclasses import replace

from domain.catalog.app import App
from domain.provisioning.epic_games import EPIC, EpicInstall, epic_shelf
from domain.provisioning.game_origin import launcher_of

_FABLE = EpicInstall("Snapdragon 1", "ns", "item", "Fable", main_app_name="Snapdragon 1")


def _tile(install=_FABLE):
    return epic_shelf([install]).games[0]


def test_a_game_starts_through_the_client_without_its_window():
    app = _tile().app
    assert app.command == "epicgameslauncher"
    assert app.args == ("com.epicgames.launcher://apps/ns%3Aitem%3ASnapdragon%201?action=launch&silent=true",)
    assert _tile().key == "epic_Snapdragon_1"


def test_only_complete_games_are_listed():
    add_on = replace(_FABLE, app_name="Hat", main_app_name="Snapdragon 1")
    plugin = replace(_FABLE, is_game=False)
    half = replace(_FABLE, is_complete=False)
    assert epic_shelf([add_on, plugin, half]).games == []


def test_a_game_that_names_no_main_game_is_listed():
    assert len(epic_shelf([replace(_FABLE, main_app_name="")]).games) == 1


def test_a_pinned_tile_still_knows_its_game_and_launcher():
    _, pinned = App.from_desktop_entry(_tile().app.to_desktop_entry(1))
    assert pinned.args == _tile().app.args
    assert pinned.epic_app_name == "Snapdragon 1"
    assert pinned.window_match_keys == ("epic_app_snapdragon 1",)
    assert pinned.launch_client == "epicgameslauncher"
    assert launcher_of(pinned) is EPIC


def test_the_epic_client_itself_opens_no_game():
    client = App(name="Epic Games Launcher", command="C:\\Epic\\EpicGamesLauncher.exe")
    assert client.epic_app_name is None
    assert client.launch_client is None
