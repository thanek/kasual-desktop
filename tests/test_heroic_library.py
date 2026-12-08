import hashlib
import json
import sys

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux Heroic layout")

from infrastructure.linux.catalog.heroic_library import HeroicConfig, HeroicLibrary

_COVER_URL = "https://cdn.example/hades_square.jpg"


def _write(config, relative, content):
    path = config / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content), encoding="utf-8")


def _epic_game(config, app_name, title, is_dlc=False):
    _write(config, "legendaryConfig/legendary/installed.json",
           {app_name: {"app_name": app_name, "title": title, "is_dlc": is_dlc}})


def _cached_image(config, url):
    path = config / "images-cache" / hashlib.sha256(url.encode()).hexdigest()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"jpg")
    return str(path)


def _shelf(*configs):
    return HeroicLibrary(configs).shelf()


def _names(shelf):
    return [game.app.name for game in shelf.games]


@pytest.fixture
def config(tmp_path):
    return tmp_path / "heroic"


@pytest.fixture
def native(config):
    return HeroicConfig(config, ("heroic",))


def test_games_from_every_store_are_listed(config, native):
    _epic_game(config, "Min", "Hades")
    _write(config, "gog_store/installed.json", {"installed": [{"appName": "1207658924"}]})
    _write(config, "store_cache/gog_library.json", {"games": [{"app_name": "1207658924", "title": "Celeste"}]})
    _write(config, "nile_config/nile/installed.json", [{"id": "amzn1.adg.product.1"}])
    _write(config, "store_cache/nile_library.json", {"library": [{"app_name": "amzn1.adg.product.1", "title": "Fallout 3"}]})
    _write(config, "sideload_apps/library.json", {"games": [
        {"app_name": "x1", "title": "Doom", "is_installed": True},
        {"app_name": "x2", "title": "Quake", "is_installed": False},
    ]})
    assert _names(_shelf(native)) == ["Celeste", "Doom", "Fallout 3", "Hades"]


def test_only_installed_games_of_a_store_library_are_listed(config, native):
    _write(config, "store_cache/gog_library.json", {"games": [{"app_name": "1", "title": "Owned, not installed"}]})
    assert _names(_shelf(native)) == []


def test_an_installed_game_missing_from_the_library_cache_keeps_its_installed_title(config, native):
    _epic_game(config, "Min", "Hades")
    assert _names(_shelf(native)) == ["Hades"]


def test_an_install_without_any_title_is_skipped(config, native):
    _write(config, "gog_store/installed.json", {"installed": [{"appName": "1"}]})
    assert _names(_shelf(native)) == []


def test_downloadable_content_is_left_out(config, native):
    _epic_game(config, "MinOst", "Hades Soundtrack", is_dlc=True)
    assert _names(_shelf(native)) == []


def test_a_game_installed_by_both_heroics_is_listed_once_through_the_first(tmp_path):
    native, flatpak = tmp_path / "native", tmp_path / "flatpak"
    _epic_game(native, "Min", "Hades")
    _epic_game(flatpak, "Min", "Hades")
    shelf = _shelf(HeroicConfig(native, ("heroic",)), HeroicConfig(flatpak, ("flatpak", "run", "hgl")))
    assert [game.app.command for game in shelf.games] == ["heroic"]


def test_games_of_a_flatpak_heroic_launch_through_flatpak(tmp_path):
    flatpak = tmp_path / "flatpak"
    _epic_game(flatpak, "Min", "Hades")
    shelf = _shelf(HeroicConfig(tmp_path / "nowhere", ("heroic",)),
                   HeroicConfig(flatpak, ("flatpak", "run", "hgl")))
    assert shelf.games[0].app.command == "flatpak"


def test_corrupt_files_are_skipped(config, native):
    (config / "legendaryConfig" / "legendary").mkdir(parents=True)
    (config / "legendaryConfig" / "legendary" / "installed.json").write_text("{", encoding="utf-8")
    _write(config, "gog_store/installed.json", ["not", "a", "mapping"])
    assert _names(_shelf(native)) == []


def test_the_cover_comes_from_the_heroic_image_cache(config, native):
    _epic_game(config, "Min", "Hades")
    _write(config, "store_cache/legendary_library.json",
           {"library": [{"app_name": "Min", "title": "Hades", "art_square": _COVER_URL}]})
    cover = _cached_image(config, _COVER_URL)
    assert _shelf(native).games[0].app.icon_theme == cover


def test_an_epic_cover_is_found_at_the_size_the_heroic_grid_requested(config, native):
    _epic_game(config, "Min", "Hades")
    _write(config, "store_cache/legendary_library.json",
           {"library": [{"app_name": "Min", "title": "Hades", "art_square": _COVER_URL}]})
    cover = _cached_image(config, f"{_COVER_URL}?h=400&resize=1&w=300")
    assert _shelf(native).games[0].app.icon_theme == cover


def test_the_landscape_cover_stands_in_for_an_uncached_square_one(config, native):
    _epic_game(config, "Min", "Hades")
    landscape = "https://cdn.example/hades_wide.jpg"
    _write(config, "store_cache/legendary_library.json",
           {"library": [{"app_name": "Min", "title": "Hades", "art_square": _COVER_URL, "art_cover": landscape}]})
    cover = _cached_image(config, landscape)
    assert _shelf(native).games[0].app.icon_theme == cover


def test_a_sideloaded_game_uses_its_own_local_cover(config, native, tmp_path):
    cover = tmp_path / "doom.png"
    cover.write_bytes(b"png")
    _write(config, "sideload_apps/library.json",
           {"games": [{"app_name": "x1", "title": "Doom", "is_installed": True, "art_square": f"file://{cover}"}]})
    assert _shelf(native).games[0].app.icon_theme == str(cover)


def test_an_uncached_cover_leaves_the_glyph(config, native):
    _epic_game(config, "Min", "Hades")
    _write(config, "store_cache/legendary_library.json",
           {"library": [{"app_name": "Min", "title": "Hades", "art_square": _COVER_URL}]})
    assert _shelf(native).games[0].app.icon_theme is None
