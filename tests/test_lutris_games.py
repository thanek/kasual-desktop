from domain.provisioning.lutris_games import LutrisInstall, lutris_shelf


def _install(game_id=1, slug="the-witcher", name="The Witcher", runner="wine", **rest):
    return LutrisInstall(game_id, slug, name, runner, **rest)


def _only_game(install):
    return lutris_shelf([install]).games[0]


def test_the_shelf_lists_games_alphabetically_under_lutris():
    shelf = lutris_shelf([_install(1, "hades", "hades"), _install(2, "celeste", "Celeste")])
    assert shelf.launcher == "Lutris"
    assert [game.app.name for game in shelf.games] == ["Celeste", "hades"]


def test_a_game_hidden_in_lutris_stays_off_the_shelf():
    assert lutris_shelf([_install(hidden=True)]).games == []


def test_a_steam_game_lutris_lists_is_left_to_the_steam_shelf():
    assert lutris_shelf([_install(runner="steam")]).games == []


def test_a_game_tile_asks_lutris_to_run_the_game_by_its_id():
    app = _only_game(_install(game_id=7)).app
    assert (app.command, app.args) == ("lutris", ("lutris:rungameid/7",))
    assert app.categories == ("Game",)


def test_a_flatpak_lutris_runs_its_games_through_flatpak():
    app = _only_game(_install(game_id=7, lutris=("flatpak", "run", "net.lutris.Lutris"))).app
    assert (app.command, app.args) == ("flatpak", ("run", "net.lutris.Lutris", "lutris:rungameid/7"))


def test_the_tile_key_is_safe_as_a_file_name():
    assert _only_game(_install(slug="my game/2")).key == "lutris_my_game_2"


def test_a_game_shows_its_cover_or_else_the_lutris_glyph():
    with_cover = _only_game(_install(artwork="/data/coverart/the-witcher.jpg")).app
    without = _only_game(_install()).app
    assert (with_cover.icon_theme, without.icon_theme, without.icon) == (
        "/data/coverart/the-witcher.jpg", None, "fa5s.gamepad")
