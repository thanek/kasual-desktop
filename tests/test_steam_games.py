from domain.provisioning.steam_games import SteamInstall, steam_game, steam_shelf

_INSTALLED = 4
_INSTALLED_UPDATE_PENDING = 516
_DOWNLOADING = 1026


def test_the_shelf_lists_games_alphabetically_under_steam():
    shelf = steam_shelf([SteamInstall("2", "witcher", _INSTALLED), SteamInstall("1", "Cyberpunk", _INSTALLED)])
    assert shelf.launcher == "Steam"
    assert [game.app.name for game in shelf.games] == ["Cyberpunk", "witcher"]


def test_proton_runtimes_and_redistributables_are_not_games():
    tools = [SteamInstall("1493710", "Proton Experimental", _INSTALLED),
             SteamInstall("1628350", "Steam Linux Runtime 3.0 (sniper)", _INSTALLED),
             SteamInstall("228980", "Steamworks Common Redistributables", _INSTALLED)]
    assert steam_shelf(tools).games == []


def test_an_installed_game_waiting_for_an_update_is_offered():
    assert steam_shelf([SteamInstall("1", "Fable", _INSTALLED_UPDATE_PENDING)]).games


def test_a_game_still_downloading_is_not_offered():
    assert steam_shelf([SteamInstall("1", "Fable", _DOWNLOADING)]).games == []


def test_a_game_tile_launches_the_game_through_steam_and_shows_its_header():
    candidate = steam_game(SteamInstall("1091500", "Cyberpunk 2077", _INSTALLED, "/cache/header.jpg"))
    assert candidate.key == "steam_1091500"
    assert candidate.app.steam_app_id == "1091500"
    assert candidate.app.icon_theme == "/cache/header.jpg"
    assert candidate.app.categories == ("Game",)
    assert candidate.default_selected is False


def test_a_game_without_artwork_falls_back_to_the_steam_glyph():
    app = steam_game(SteamInstall("1", "Fable", _INSTALLED)).app
    assert app.icon_theme is None
    assert app.icon == "fa5b.steam"
