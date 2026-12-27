import json
import sys

import pytest

if sys.platform != "win32":
    pytest.skip("reads Windows paths", allow_module_level=True)

from infrastructure.windows import epic
from infrastructure.windows.catalog.epic_library import EpicLibrary


def _manifest(folder, app_name, title, **fields):
    record = {"AppName": app_name, "DisplayName": title, "CatalogNamespace": "ns", "CatalogItemId": "item",
              "MainGameAppName": app_name, "AppCategories": ["public", "games", "applications"],
              "InstallLocation": f"D:\\Epic\\{app_name}", "bIsIncompleteInstall": False, **fields}
    (folder / f"{app_name}.item").write_text(json.dumps(record), encoding="utf-8")


@pytest.fixture
def manifests(tmp_path, monkeypatch):
    epic._installs_as_of.cache_clear()
    monkeypatch.setattr(epic, "manifests_dir", lambda: tmp_path)
    return tmp_path


def test_installed_games_are_listed_by_name(manifests):
    _manifest(manifests, "Min", "Hades")
    _manifest(manifests, "Sugar", "Celeste")
    _manifest(manifests, "UE", "Unreal Engine", AppCategories=["engines"])
    _manifest(manifests, "Half", "Downloading", bIsIncompleteInstall=True)
    assert [game.app.name for game in EpicLibrary(manifests).shelf().games] == ["Celeste", "Hades"]


def test_an_unreadable_manifest_does_not_hide_the_others(manifests):
    _manifest(manifests, "Min", "Hades")
    (manifests / "broken.item").write_text("{", encoding="utf-8")
    (manifests / "list.item").write_text("[]", encoding="utf-8")
    assert len(EpicLibrary(manifests).shelf().games) == 1


def test_no_epic_launcher_means_an_empty_shelf(tmp_path):
    assert EpicLibrary(tmp_path / "missing").shelf().games == []


def test_a_game_is_known_by_the_folder_its_exe_runs_from(manifests):
    _manifest(manifests, "Min", "Hades")
    assert epic.epic_app_name_of(r"d:\epic\min\x64\Hades.exe") == "Min"
    assert epic.epic_app_name_of(r"D:\Epic\Minecraft\game.exe") is None
    assert epic.epic_app_name_of("") is None


def test_a_missing_manifests_folder_names_no_game(tmp_path, monkeypatch):
    monkeypatch.setattr(epic, "manifests_dir", lambda: tmp_path / "missing")
    assert epic.epic_app_name_of(r"D:\Epic\Min\Hades.exe") is None
