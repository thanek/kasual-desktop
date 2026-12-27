import os
import sys

import pytest

from infrastructure.common.catalog.steam_library import SteamLibrary


def _manifest(library, app_id, name, state_flags=4):
    path = library / "steamapps" / f"appmanifest_{app_id}.acf"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'"AppState"\n{{\n\t"appid"\t"{app_id}"\n\t"name"\t"{name}"\n'
                    f'\t"StateFlags"\t"{state_flags}"\n}}\n', encoding="utf-8")


def _library_folders(root, *libraries):
    entries = "".join(f'\t"{i}"\n\t{{\n\t\t"path"\t"{path.as_posix()}"\n\t}}\n'
                      for i, path in enumerate([root, *libraries]))
    path = root / "steamapps" / "libraryfolders.vdf"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'"libraryfolders"\n{{\n{entries}}}\n', encoding="utf-8")


def _artwork(root, relative, mtime=None):
    path = root / "appcache" / "librarycache" / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"jpg")
    if mtime is not None:
        os.utime(path, (mtime, mtime))
    return str(path)


def _names(shelf):
    return [game.app.name for game in shelf.games]


@pytest.fixture
def root(tmp_path):
    return tmp_path / "Steam"


def test_games_from_every_library_folder_are_listed(root, tmp_path):
    games_drive = tmp_path / "mnt" / "Gry" / "Steam"
    _library_folders(root, games_drive)
    _manifest(root, "1493710", "Proton Experimental")
    _manifest(games_drive, "1091500", "Cyberpunk 2077")
    _manifest(games_drive, "292030", "The Witcher 3")
    assert _names(SteamLibrary([root]).shelf()) == ["Cyberpunk 2077", "The Witcher 3"]


def test_the_steam_root_counts_even_without_libraryfolders(root):
    _manifest(root, "1", "Game")
    assert _names(SteamLibrary([root]).shelf()) == ["Game"]


@pytest.mark.skipif(sys.platform == "win32", reason="Windows reserves symlinks for administrators")
def test_a_root_reached_by_two_paths_lists_each_game_once(root, tmp_path):
    _library_folders(root)
    _manifest(root, "1", "Game")
    link = tmp_path / "steam-link"
    link.symlink_to(root)
    assert _names(SteamLibrary([root, link]).shelf()) == ["Game"]


def test_missing_roots_and_libraries_are_skipped(root, tmp_path):
    _library_folders(root, tmp_path / "unmounted")
    _manifest(root, "1", "Game")
    assert _names(SteamLibrary([tmp_path / "nowhere", root]).shelf()) == ["Game"]


def test_a_malformed_manifest_is_skipped(root):
    _manifest(root, "1", "Game")
    (root / "steamapps" / "appmanifest_2.acf").write_text('"AppState" { "appid" ', encoding="utf-8")
    assert _names(SteamLibrary([root]).shelf()) == ["Game"]


@pytest.mark.parametrize("relative", ["1/header.jpg", "1/library_header.jpg",
                                      "1/0a1b/library_header.jpg", "1/0a1b/header.jpg",
                                      "1_header.jpg"])
def test_the_header_artwork_is_found_in_every_cache_layout(root, relative):
    _manifest(root, "1", "Game")
    expected = _artwork(root, relative)
    assert SteamLibrary([root]).shelf().games[0].app.icon_theme == expected


def test_the_newest_header_wins_and_localized_ones_are_ignored(root):
    _manifest(root, "1", "Game")
    _artwork(root, "1/old/library_header.jpg", mtime=1_000)
    newest = _artwork(root, "1/new/library_header.jpg", mtime=2_000)
    _artwork(root, "1/library_header_polish.jpg", mtime=3_000)
    assert SteamLibrary([root]).shelf().games[0].app.icon_theme == newest


@pytest.mark.parametrize("relative", ["1/library_600x900.jpg", "1/0a1b/library_600x900.jpg",
                                      "1/library_capsule.jpg", "1/0a1b/library_capsule.jpg",
                                      "1_library_600x900.jpg"])
def test_the_cover_is_preferred_over_the_header(root, relative):
    _manifest(root, "1", "Game")
    _artwork(root, "1/header.jpg", mtime=9_000)
    cover = _artwork(root, relative, mtime=1_000)
    assert SteamLibrary([root]).shelf().games[0].app.icon_theme == cover


def test_a_localized_cover_is_ignored(root):
    _manifest(root, "1", "Game")
    header = _artwork(root, "1/header.jpg")
    _artwork(root, "1/library_600x900_polish.jpg")
    assert SteamLibrary([root]).shelf().games[0].app.icon_theme == header


def test_a_game_without_cached_artwork_has_none(root):
    _manifest(root, "1", "Game")
    assert SteamLibrary([root]).shelf().games[0].app.icon_theme is None


@pytest.mark.parametrize("relative", [
    "1/library_600x900_polish.jpg", "1/0a1b/library_capsule_polish.jpg", "1/0a1b/library_header_polish.jpg"])
def test_localized_artwork_is_used_when_there_is_no_other(root, relative):
    _manifest(root, "1", "Game")
    artwork = _artwork(root, relative)
    assert SteamLibrary([root]).shelf().games[0].app.icon_theme == artwork
