from domain.catalog.app import App
from domain.provisioning.game_origin import launcher_of


def _app(command, *args):
    return App(name="Game", command=command, args=args)


def test_a_steam_game_comes_from_steam():
    assert launcher_of(_app("steam", "steam://rungameid/292030")).name == "Steam"


def test_a_heroic_game_comes_from_heroic_even_through_flatpak():
    app = _app("flatpak", "run", "com.heroicgameslauncher.hgl", "--no-gui",
               "heroic://launch?appName=Min&runner=legendary")
    assert launcher_of(app).name == "Heroic"


def test_a_lutris_game_comes_from_lutris():
    assert launcher_of(_app("lutris", "lutris:rungameid/1")).name == "Lutris"


def test_the_launchers_themselves_and_other_apps_come_from_no_library():
    assert launcher_of(_app("steam", "steam://open/bigpicture")) is None
    assert launcher_of(_app("heroic", "--fullscreen")) is None
    assert launcher_of(_app("firefox")) is None
