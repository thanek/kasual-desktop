import sqlite3
import sys
from contextlib import closing

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux Lutris layout")

from infrastructure.linux.catalog.lutris_library import LutrisData, LutrisLibrary


def _database(data, games, hidden=(), with_categories=True):
    data.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(data / "pga.db")) as db:
        db.execute("CREATE TABLE games (id INTEGER PRIMARY KEY, name TEXT, slug TEXT, runner TEXT, "
                   "installed INTEGER)")
        db.executemany("INSERT INTO games VALUES (?, ?, ?, ?, ?)", games)
        if with_categories:
            db.execute("CREATE TABLE categories (id INTEGER PRIMARY KEY, name TEXT)")
            db.execute("CREATE TABLE games_categories (game_id INTEGER, category_id INTEGER)")
            db.execute("INSERT INTO categories VALUES (1, '.hidden')")
            db.executemany("INSERT INTO games_categories VALUES (?, 1)", [(i,) for i in hidden])
        db.commit()


def _place(tmp_path, name="native", lutris=("lutris",)):
    return LutrisData(tmp_path / name / "data", tmp_path / name / "cache", lutris)


def _names(*places):
    return [game.app.name for game in LutrisLibrary(places).shelf().games]


def test_lists_only_installed_games(tmp_path):
    place = _place(tmp_path)
    _database(place.data, [(1, "The Witcher", "the-witcher", "wine", 1), (2, "Gone", "gone", "wine", 0)])
    assert _names(place) == ["The Witcher"]


def test_leaves_out_the_games_hidden_in_lutris(tmp_path):
    place = _place(tmp_path)
    _database(place.data, [(1, "The Witcher", "the-witcher", "wine", 1), (2, "Doom", "doom", "dosbox", 1)],
              hidden=[2])
    assert _names(place) == ["The Witcher"]


def test_an_older_database_without_categories_still_lists_its_games(tmp_path):
    place = _place(tmp_path)
    _database(place.data, [(1, "The Witcher", "the-witcher", "wine", 1)], with_categories=False)
    assert _names(place) == ["The Witcher"]


def test_the_cover_comes_from_lutris_coverart_then_the_cache_then_the_banner(tmp_path):
    place = _place(tmp_path)
    _database(place.data, [(1, "A", "a", "wine", 1), (2, "B", "b", "wine", 1), (3, "C", "c", "wine", 1)])
    for folder, slug in ((place.data / "coverart", "a"), (place.cache / "coverart", "b"),
                         (place.data / "banners", "c"), (place.data / "banners", "a")):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{slug}.jpg").write_bytes(b"jpg")
    covers = [game.app.icon_theme for game in LutrisLibrary([place]).shelf().games]
    assert covers == [str(place.data / "coverart" / "a.jpg"), str(place.cache / "coverart" / "b.jpg"),
                      str(place.data / "banners" / "c.jpg")]


def test_a_game_in_both_lutris_installs_is_listed_once_from_the_native_one(tmp_path):
    native = _place(tmp_path)
    flatpak = _place(tmp_path, "flatpak", ("flatpak", "run", "net.lutris.Lutris"))
    _database(native.data, [(1, "The Witcher", "the-witcher", "wine", 1)])
    _database(flatpak.data, [(4, "The Witcher", "the-witcher", "wine", 1), (5, "Doom", "doom", "dosbox", 1)])
    games = LutrisLibrary([native, flatpak]).shelf().games
    assert [(game.app.name, game.app.command) for game in games] == [
        ("Doom", "flatpak"), ("The Witcher", "lutris")]


def test_without_lutris_the_shelf_is_empty(tmp_path):
    assert _names(_place(tmp_path)) == []


def test_an_unreadable_database_leaves_the_shelf_empty(tmp_path):
    place = _place(tmp_path)
    place.data.mkdir(parents=True)
    (place.data / "pga.db").write_text("not a database")
    assert _names(place) == []
