import sys
from unittest.mock import patch

import pytest

if sys.platform != "win32":
    pytest.skip("reads Windows paths", allow_module_level=True)

from domain.catalog.app import App
from domain.catalog.window import Window
from infrastructure.windows import steam
from infrastructure.windows.wm import window_manager


@pytest.fixture
def library(tmp_path, monkeypatch):
    monkeypatch.setattr(steam, "_known_games", {})
    steamapps = tmp_path / "SteamLibrary" / "steamapps"
    steamapps.mkdir(parents=True)
    (steamapps / "appmanifest_1448600.acf").write_text(
        '"AppState"\n{\n"appid" "1448600"\n"installdir" "Sheepy_v1.2"\n}\n', encoding="utf-8")
    return steamapps


def _exe(library, folder: str) -> str:
    return str(library / "common" / folder / "bin" / "game.exe")


def test_a_game_is_known_by_the_library_folder_its_exe_runs_from(library):
    assert steam.steam_app_id_of(_exe(library, "Sheepy_v1.2")) == "1448600"


def test_the_folder_is_found_whatever_its_letter_case(library):
    assert steam.steam_app_id_of(_exe(library, "sheepy_V1.2").replace("steamapps", "SteamApps")) == "1448600"


def test_a_folder_without_a_manifest_is_no_steam_game(library):
    assert steam.steam_app_id_of(_exe(library, "Leftovers")) is None


def test_an_unreadable_manifest_does_not_hide_the_others(library):
    (library / "appmanifest_1.acf").write_text("}", encoding="utf-8")
    assert steam.steam_app_id_of(_exe(library, "Sheepy_v1.2")) == "1448600"


@pytest.mark.parametrize("exe", ["", r"C:\Program Files (x86)\Steam\steam.exe", r"D:\steamapps\common\game.exe"])
def test_an_exe_outside_a_games_folder_is_no_steam_game(exe):
    assert steam.steam_app_id_of(exe) is None


def test_the_window_of_a_steam_game_belongs_to_its_tile(library, qapp):
    tile = App(name="Sheepy", command="steam", args=("steam://rungameid/1448600",))
    window = Window(id="1", title="Sheepy", pid=7, resource_class="game")
    with patch.object(window_manager, "_get_exe_path", return_value=_exe(library, "Sheepy_v1.2")):
        identified = window_manager.WindowsWindowManager()._identified(window)
    assert identified.matches_app(tile)
