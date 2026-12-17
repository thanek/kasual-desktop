"""Which windows belong to the store client a game tile starts through."""

import pytest

from domain.catalog.app import App
from domain.catalog.window import Window


def _tile(command, *args):
    return App(name="Game", command=command, args=args, id="game")


def _window(resource_class="", desktop_file=""):
    return Window(id="w", title="", pid=7, resource_class=resource_class,
                  desktop_file=desktop_file)


@pytest.mark.parametrize("tile, client_window", [
    (_tile("steam", "steam://rungameid/292030"), _window(resource_class="steam")),
    (_tile("flatpak", "run", "com.valvesoftware.Steam", "steam://rungameid/1"),
     _window(resource_class="steam")),
    (_tile("heroic", "--no-gui", "heroic://launch?appName=x&runner=legendary"),
     _window(resource_class="heroic")),
    (_tile("flatpak", "run", "com.heroicgameslauncher.hgl", "heroic://launch?appName=x"),
     _window(desktop_file="com.heroicgameslauncher.hgl.desktop")),
    (_tile("lutris", "lutris:rungameid/12"), _window(resource_class="net.lutris.Lutris")),
])
def test_store_client_window_belongs_to_the_tile(tile, client_window):
    assert client_window.belongs_to_store_client_of(tile)


def test_another_store_client_window_does_not_belong_to_the_tile():
    steam_game = _tile("steam", "steam://rungameid/292030")
    assert not _window(resource_class="heroic").belongs_to_store_client_of(steam_game)


def test_an_ordinary_app_has_no_store_client():
    konsole = _tile("konsole")
    assert not _window(resource_class="steam").belongs_to_store_client_of(konsole)


def test_a_store_client_window_is_not_the_game_itself():
    steam_game = _tile("steam", "steam://rungameid/292030")
    assert not _window(resource_class="steam").matches_app(steam_game)
