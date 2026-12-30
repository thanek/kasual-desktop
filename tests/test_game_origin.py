from domain.catalog.app import App


def _app(command, *args):
    return App(name="Game", command=command, args=args)


def test_a_steam_game_comes_from_steam():
    assert _app("steam", "steam://rungameid/292030").store.name == "Steam"


def test_a_heroic_game_comes_from_heroic_even_through_flatpak():
    app = _app("flatpak", "run", "com.heroicgameslauncher.hgl", "--no-gui",
               "heroic://launch?appName=Min&runner=legendary")
    assert app.store.name == "Heroic"


def test_a_lutris_game_comes_from_lutris():
    assert _app("lutris", "lutris:rungameid/1").store.name == "Lutris"


def test_the_launchers_themselves_and_other_apps_come_from_no_library():
    assert _app("steam", "steam://open/bigpicture").store is None
    assert _app("heroic", "--fullscreen").store is None
    assert _app("firefox").store is None
