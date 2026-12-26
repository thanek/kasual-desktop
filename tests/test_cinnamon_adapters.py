"""Tests for the Cinnamon adapters: enabling the helper extension, the window manager over it, and the wallpaper."""

import subprocess
from unittest.mock import patch

import pytest

from infrastructure.cinnamon import extension
from infrastructure.cinnamon.display.wallpaper import CinnamonSystemWallpaper
from infrastructure.cinnamon.helper import EXTENSION_UUID, bus
from infrastructure.cinnamon.wm.window_manager import CinnamonWindowManager
from infrastructure.linux import cli

_BUS_CALL = "infrastructure.linux.shell_extension.ShellExtensionBus.call"


def _gsettings_answering(enabled: str):
    calls = []

    def run(args, **_kwargs):
        calls.append(args)
        out = enabled if args[1] == "get" else ""
        return subprocess.CompletedProcess(args, 0, stdout=out + "\n")
    return run, calls


@pytest.fixture
def no_waiting():
    with patch.object(extension.time, "sleep"):
        yield


class TestEnablingTheHelper:
    def test_a_running_helper_is_left_alone(self):
        with patch.object(bus, "answers", return_value=True), \
             patch.object(cli.subprocess, "run") as run:
            assert extension.ensure_helper_running() is True
        run.assert_not_called()

    def test_the_helper_joins_the_extensions_already_enabled(self, no_waiting):
        run, calls = _gsettings_answering("['someone-else@example.org']")
        with patch.object(bus, "answers", side_effect=[False, True]), \
             patch.object(cli.subprocess, "run", side_effect=run):
            assert extension.ensure_helper_running() is True
        assert calls[-1] == ["gsettings", "set", "org.cinnamon", "enabled-extensions",
                             str(["someone-else@example.org", EXTENSION_UUID])]

    def test_an_empty_typed_list_is_read_as_empty(self, no_waiting):
        run, calls = _gsettings_answering("@as []")
        with patch.object(bus, "answers", side_effect=[False, True]), \
             patch.object(cli.subprocess, "run", side_effect=run):
            extension.ensure_helper_running()
        assert calls[-1][-1] == str([EXTENSION_UUID])

    def test_an_enabled_helper_that_never_answers_is_reported_missing(self, no_waiting):
        run, calls = _gsettings_answering(f"['{EXTENSION_UUID}']")
        with patch.object(bus, "answers", return_value=False), \
             patch.object(cli.subprocess, "run", side_effect=run):
            assert extension.ensure_helper_running() is False
        assert [c[1] for c in calls] == ["get"]

    def test_without_gsettings_nothing_is_enabled(self):
        with patch.object(bus, "answers", return_value=False), \
             patch.object(cli.subprocess, "run", side_effect=FileNotFoundError):
            assert extension.ensure_helper_running() is False


class TestWindowManager:
    def test_lists_the_windows_the_extension_reports(self, qapp):
        raw = ('[{"id": "7", "title": "Sheepy", "pid": 4242, "wm_class": "sheepy", '
               '"desktop_file": "", "active": true, "fullscreen": true, "minimized": false}]')
        with patch.object(bus, "list_windows_json", return_value=raw):
            windows = CinnamonWindowManager()._enum_windows()
        assert [(w.id, w.pid, w.active, w.fullscreen, w.in_sight) for w in windows] == [
            ("7", 4242, True, True, True)]

    def test_window_operations_go_to_the_cinnamon_helper(self, qapp):
        with patch(_BUS_CALL) as call:
            wm = CinnamonWindowManager()
            wm.activate_window("7")
            wm.put_away_window("7")
            wm.close_window("7")
        assert [c.args for c in call.call_args_list] == [
            ("ActivateWindow", "7"), ("MinimizeWindow", "7"), ("CloseWindow", "7")]
        assert bus.service == "org.consoledesktop.CinnamonHelper"


class TestWallpaper:
    def test_reads_cinnamons_background_and_ignores_dark_mode(self, tmp_path):
        picture = tmp_path / "mint.jpg"
        picture.write_bytes(b"jpg")
        with patch.object(CinnamonSystemWallpaper, "_gsettings",
                          return_value=f"file://{picture}") as gsettings:
            wallpaper = CinnamonSystemWallpaper().current()
        assert wallpaper.image_path == str(picture)
        gsettings.assert_called_once_with("org.cinnamon.desktop.background", "picture-uri")
