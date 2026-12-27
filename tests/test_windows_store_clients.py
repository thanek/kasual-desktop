import sys
from unittest.mock import patch

import pytest

if sys.platform != "win32":
    pytest.skip("reads the Windows registry", allow_module_level=True)

from domain.catalog.app import App
from domain.catalog.window import Window
from infrastructure.windows import store_clients
from infrastructure.windows.wm import window_manager


@pytest.mark.parametrize("registered, program", [
    (r'"C:\Program Files\Heroic\Heroic.exe" "%1"', r"C:\Program Files\Heroic\Heroic.exe"),
    (r"C:\Heroic\Heroic.exe %1", r"C:\Heroic\Heroic.exe"),
    ("", None),
])
def test_a_client_is_the_program_its_protocol_opens(registered, program):
    with patch("winreg.QueryValue", return_value=registered):
        assert store_clients.store_client("heroic") == program


def test_a_client_that_registered_no_protocol_is_not_installed():
    with patch("winreg.QueryValue", side_effect=FileNotFoundError):
        assert store_clients.store_client("epicgameslauncher") is None


def test_steam_is_found_its_own_way():
    with patch.object(store_clients, "steam_client", return_value=r"C:\Steam\steam.exe"):
        assert store_clients.store_client("steam") == r"C:\Steam\steam.exe"


def test_any_other_command_is_no_store_client():
    assert store_clients.store_client(r"C:\Windows\notepad.exe") is None


def _identified(environment, epic_app_name=None):
    window = Window(id="1", title="Hades", pid=7, resource_class="hades")
    with patch.object(window_manager, "_get_exe_path", return_value=r"D:\Games\Hades.exe"), \
         patch.object(window_manager, "environment", return_value=environment), \
         patch.object(window_manager, "epic_app_name_of", return_value=epic_app_name):
        return window_manager.WindowsWindowManager()._identified(window)


def test_the_window_of_a_heroic_game_belongs_to_its_tile(qapp):
    tile = App(name="Hades", command="heroic", args=("heroic://launch?appName=Min&runner=legendary",))
    assert _identified({"HEROIC_APP_NAME": "Min"}).matches_app(tile)
    assert not _identified({"HEROIC_APP_NAME": "Other"}).matches_app(tile)


def test_the_window_of_an_epic_game_belongs_to_its_tile(qapp):
    tile = App(name="Hades", command="epicgameslauncher",
               args=("com.epicgames.launcher://apps/ns%3Aitem%3AMin?action=launch&silent=true",))
    assert _identified({}, "Min").matches_app(tile)
    assert not _identified({}).matches_app(tile)
