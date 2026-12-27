import os
import subprocess
import sys

import pytest

if sys.platform != 'win32':
    pytest.skip('reads the windows of Windows', allow_module_level=True)

from tests.behavioral.harness import processes
from tests.behavioral.harness.named_interpreter import NamedInterpreters
from tests.behavioral.harness.screen_holder import check_app_keeps_screen
from tests.behavioral.harness.sources.win32 import stack_beside_kd
from tests.behavioral.harness.window_source import EventLog

KD_PID = 2153
GAME = 'kasual-fake-game'


def _window(pid: int = 7, *, focused=False, minimized=False, an_apps_own=True,
            app_id: str = GAME) -> dict:
    return {'id': str(pid), 'title': app_id, 'app_id': app_id, 'pid': pid, 'focused': focused,
            'fullscreen': False, 'covers_screen': True, 'minimized': minimized,
            'an_apps_own': an_apps_own}


KD_MENU = _window(KD_PID, focused=True, app_id='python')


def _beneath_kd(stack: list[dict]) -> list[int]:
    return [window['pid'] for window in stack if window['right_beneath_kd']]


class TestStackBesideKd:
    def test_kd_and_the_shells_windows_are_left_out(self):
        stack = stack_beside_kd([KD_MENU, _window(3, an_apps_own=False), _window()], KD_PID)
        assert [window['pid'] for window in stack] == [7]

    def test_the_first_window_not_minimized_is_right_beneath_kd(self):
        windows = [KD_MENU, _window(5, minimized=True), _window(7), _window(8)]
        assert _beneath_kd(stack_beside_kd(windows, KD_PID)) == [7]

    def test_nothing_is_beneath_kd_while_another_app_has_the_focus(self):
        assert _beneath_kd(stack_beside_kd([_window(focused=True), _window(8)], KD_PID)) == []


class TestAGameUnderTheMenu:
    def _verdict(self, windows: list[dict], capsys) -> str:
        log = EventLog()
        log.append('init', '', stack_beside_kd(windows, KD_PID))
        check_app_keeps_screen(log, GAME, under='menu', watched_s=0.05)
        return capsys.readouterr().out

    def test_holds_the_screen_right_beneath_kd(self, qapp, capsys):
        assert 'PASS' in self._verdict([KD_MENU, _window()], capsys)

    def test_does_not_hold_it_behind_another_app(self, qapp, capsys):
        assert 'FAIL' in self._verdict([KD_MENU, _window(9, app_id='other'), _window()], capsys)


def test_a_named_interpreter_runs_under_its_own_name(tmp_path):
    interpreter = NamedInterpreters(tmp_path).named(GAME)
    running = subprocess.Popen([interpreter, '-c', 'input()', 'as', 'a-tile'],
                               stdin=subprocess.PIPE)
    try:
        assert processes.running_with('as', 'a-tile') == [running.pid]
        assert processes.running_with('a-tile', 'as') == []
    finally:
        running.communicate(b'\n', timeout=10)
    assert running.returncode == 0


def test_a_process_steam_launched_is_found_by_the_app_id_in_its_environment():
    running = subprocess.Popen([sys.executable, '-c', 'input()'], stdin=subprocess.PIPE,
                               env={**os.environ, 'SteamAppId': '1448600999'})
    try:
        assert running.pid in processes.launched_by_steam('1448600999')
    finally:
        running.communicate(b'\n', timeout=10)
