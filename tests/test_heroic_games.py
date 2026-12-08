from domain.provisioning.heroic_games import HeroicInstall, heroic_shelf


def _only_game(install):
    return heroic_shelf([install]).games[0]


def test_the_shelf_lists_games_alphabetically_under_heroic():
    shelf = heroic_shelf([HeroicInstall("Min", "legendary", "hades"),
                          HeroicInstall("1207658924", "gog", "Celeste")])
    assert shelf.launcher == "Heroic"
    assert [game.app.name for game in shelf.games] == ["Celeste", "hades"]


def test_downloadable_content_is_not_a_game():
    assert heroic_shelf([HeroicInstall("Dlc", "legendary", "Hades OST", is_dlc=True)]).games == []


def test_a_game_tile_asks_heroic_to_launch_the_game_without_its_window():
    app = _only_game(HeroicInstall("Min", "legendary", "Hades")).app
    assert (app.command, app.args) == ("heroic", ("--no-gui", "heroic://launch?appName=Min&runner=legendary"))
    assert app.categories == ("Game",)


def test_a_flatpak_heroic_launches_its_games_through_flatpak():
    flatpak = ("flatpak", "run", "com.heroicgameslauncher.hgl")
    app = _only_game(HeroicInstall("1207658924", "gog", "Celeste", heroic=flatpak)).app
    assert app.command == "flatpak"
    assert app.args == ("run", "com.heroicgameslauncher.hgl", "--no-gui",
                        "heroic://launch?appName=1207658924&runner=gog")


def test_the_tile_key_is_safe_as_a_file_name():
    game = _only_game(HeroicInstall("my game/2", "sideload", "My Game"))
    assert game.key == "heroic_sideload_my_game_2"
    assert "appName=my+game%2F2" in game.app.args[-1]


def test_a_game_shows_its_cover_or_else_the_heroic_glyph():
    with_cover = _only_game(HeroicInstall("Min", "legendary", "Hades", artwork="/cache/cover")).app
    without = _only_game(HeroicInstall("Min", "legendary", "Hades")).app
    assert with_cover.icon_theme == "/cache/cover"
    assert (without.icon_theme, without.icon) == (None, "fa5s.gamepad")
