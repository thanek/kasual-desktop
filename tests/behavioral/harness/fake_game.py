"""The fake game as the harness drives it: the mode it plays in, its windows, the state it publishes, its way out."""

from __future__ import annotations

import json
import os
import signal
import time
from typing import TYPE_CHECKING

from PyQt6.QtCore import QCoreApplication, QEventLoop

from tests.behavioral.fake_game import (
    APP_ID, APP_SCRIPT, GAME, GAME_TITLE, LAUNCH_ROLE, LAUNCHER_TITLE, LOADING,
    STRAIGHT_TO_FULLSCREEN, TILE_ID, TILE_ROLE, WINDOWED_GAME, mode_file, state_file,
)
from tests.behavioral.harness import shell, timeouts
from tests.behavioral.harness.kd_client import running_pid
from tests.behavioral.harness.report import ScenarioAborted, report
from tests.behavioral.harness.screen_holder import check_app_keeps_screen, wait_until_settled
from tests.behavioral.harness.window_source import find

if TYPE_CHECKING:
    from tests.behavioral.harness.session import Session

MAX_PLAY_PRESSES = 5
_PAST_THE_LAUNCHER = frozenset({LOADING, WINDOWED_GAME, GAME})
_LOADING_AT_MOST_S = 15.0
_KD_WATCHED_EVERY_S = 0.1


def _read_state() -> dict:
    try:
        return json.loads(state_file().read_text())
    except (OSError, ValueError):
        return {}


def _parent_of(pid: int) -> int | None:
    try:
        with open(f'/proc/{pid}/stat') as stat:
            after_the_command = stat.read().rsplit(')', 1)[1].split()
    except OSError:
        return None
    return int(after_the_command[1])


def _ancestors(pid: int) -> list[int]:
    chain = []
    parent = _parent_of(pid)
    while parent:
        chain.append(parent)
        parent = _parent_of(parent)
    return chain


def _pids_running(role: str) -> list[int]:
    wanted = f'{APP_SCRIPT}\0{role}'.encode()
    found = []
    for entry in os.listdir('/proc'):
        if not entry.isdigit():
            continue
        try:
            with open(f'/proc/{entry}/cmdline', 'rb') as cmdline:
                if wanted in cmdline.read():
                    found.append(int(entry))
        except OSError:
            continue
    return found


def _terminate(pids: list[int]) -> None:
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass


class FakeGame:
    def __init__(self, session: Session, mode: str = STRAIGHT_TO_FULLSCREEN) -> None:
        self._session = session
        self._source = session.windows
        self._pad = session.pad
        self.name = session.kd.tile_name(TILE_ID)
        self.states: list[dict] = []
        self._last_recorded: dict = {}
        self._end_a_leftover_launch()
        state_file().unlink(missing_ok=True)
        mode_file().write_text(mode)
        session.record('fake_game_states', self.states)
        session.add_cleanup(self.shut_down)

    def _end_a_leftover_launch(self) -> None:
        leftover = _pids_running(LAUNCH_ROLE) + _pids_running(TILE_ROLE)
        if leftover:
            _terminate(leftover)
            report('no leftover fake game', 'WARN',
                   f'{len(leftover)} process(es) of an earlier run — closed')

    def state(self) -> dict:
        state = _read_state()
        if state != self._last_recorded:
            self.states.append({'at': time.time(), **state})
            self._last_recorded = state
        return state

    def wait_launcher(self) -> dict:
        try:
            event = self._source.wait_for(
                lambda e: bool(find(e['stack'], app_id=APP_ID, fullscreen=False)),
                timeouts.APP_START, f'the {LAUNCHER_TITLE} window')
        except TimeoutError as exc:
            report(f'{LAUNCHER_TITLE} mapped', 'FAIL', str(exc))
            raise ScenarioAborted(f'the {LAUNCHER_TITLE} never mapped') from exc
        window = find(event['stack'], app_id=APP_ID, fullscreen=False)[0]
        report(f'{LAUNCHER_TITLE} mapped', 'PASS', f'"{window["title"]}" pid={window["pid"]}')
        return window

    def check_outside_kd_process_tree(self, launcher: dict) -> None:
        what = f'the {LAUNCHER_TITLE} runs outside KD\'s process tree'
        kd_pid = running_pid()
        pid = launcher['pid'] or self.state().get('pid')
        if not pid or kd_pid is None:
            report(what, 'WARN', f'cannot tell: launcher pid={pid}, KD pid={kd_pid}')
            return
        if kd_pid in _ancestors(pid):
            report(what, 'FAIL', f'pid {pid} descends from KD (pid {kd_pid}) — the run '
                                 'would not prove that KD finds the window by its app id')
            return
        report(what, 'PASS', f'pid {pid}, parent {_parent_of(pid)} — KD has to know it by '
                             f'its app id {APP_ID!r}')

    def get_past_the_launcher(self) -> None:
        launcher = self.wait_launcher()
        self.check_outside_kd_process_tree(launcher)
        shell.check_kd_sunk_below(self._session.kd, LAUNCHER_TITLE)
        self.press_play()

    def press_play(self) -> None:
        for presses in range(1, MAX_PLAY_PRESSES + 1):
            self._pad.confirm()
            if self._wait_until_past_the_launcher(timeouts.TILE_FOCUS):
                report(f'A reached the focused {LAUNCHER_TITLE}', 'PASS',
                       f'{presses} press(es)')
                return
        unfocused = self.state().get('presses_without_focus', 0)
        report(f'A reached the focused {LAUNCHER_TITLE}', 'FAIL',
               f'{MAX_PLAY_PRESSES} press(es): {unfocused} reached it without the keyboard '
               f'focus, {MAX_PLAY_PRESSES - unfocused} never reached it — '
               f'{self._who_has_the_focus()}')
        raise ScenarioAborted(f'the {LAUNCHER_TITLE} never started the game')

    def _who_has_the_focus(self) -> str:
        self._source.catch_up()
        holder = next((w for w in self._source.last_stack() if w['focused']), None)
        if holder is None:
            return 'the compositor names no focused window'
        return f'the compositor gives the focus to "{holder["title"]}" ({holder["app_id"]})'

    def _wait_until_past_the_launcher(self, timeout_s: float) -> bool:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if self.state().get('stage') in _PAST_THE_LAUNCHER:
                return True
            QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 50)
            time.sleep(0.1)
        return False

    def check_kd_stays_away_while_loading(self) -> None:
        what = 'KD stays off the screen while the game loads with no window of its own'
        kd = self._session.kd
        deadline = time.monotonic() + _LOADING_AT_MOST_S
        loading_seen = False
        while time.monotonic() < deadline:
            stage = self.state().get('stage')
            if stage != LOADING:
                break
            loading_seen = True
            s = kd.snapshot()
            if s['desktop_visible'] or s['home_header_mapped']:
                report(what, 'FAIL', f'KD came back over the screen: visible={s["desktop_visible"]} '
                                     f'header={s["home_header_mapped"]}')
                return
            QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 50)
            time.sleep(_KD_WATCHED_EVERY_S)
        if not loading_seen:
            report(what, 'WARN', 'the game was past loading before the run looked')
            return
        if self.state().get('stage') == LOADING:
            report(what, 'FAIL', f'the game still loading after {_LOADING_AT_MOST_S}s')
            return
        report(what, 'PASS')

    def wait_windowed_game(self) -> dict:
        def windowed_game(stack: list[dict]) -> list[dict]:
            return [w for w in find(stack, app_id=APP_ID, fullscreen=False)
                    if w['title'] == GAME_TITLE]

        try:
            event = self._source.wait_for(lambda e: bool(windowed_game(e['stack'])),
                                          timeouts.APP_START, 'the fake game in a plain window')
        except TimeoutError as exc:
            report('game window mapped plain first', 'FAIL', str(exc))
            raise ScenarioAborted('the fake game never showed its plain window') from exc
        window = windowed_game(event['stack'])[0]
        report('game window mapped plain first', 'PASS', f'"{window["title"]}" pid={window["pid"]}')
        return window

    def check_windowed_game_focused(self) -> None:
        self._check_plain_window_focused(GAME_TITLE, 'the plain game window')

    def check_launcher_focused_again(self) -> None:
        self._check_plain_window_focused(LAUNCHER_TITLE, f'the {LAUNCHER_TITLE} left behind')

    def _check_plain_window_focused(self, title: str, which: str) -> None:
        what = f'{which} got the keyboard focus'
        try:
            self._source.wait_for(
                lambda e: any(w['title'] == title and w['focused']
                              for w in find(e['stack'], app_id=APP_ID, fullscreen=False)),
                timeouts.CEDE, f'{which} focused')
        except TimeoutError:
            report(what, 'FAIL', self._who_has_the_focus())
            return
        report(what, 'PASS')

    def quit_the_game_to_the_launcher(self) -> None:
        what = f'B in the game quit it back to the {LAUNCHER_TITLE}'
        for presses in range(1, MAX_PLAY_PRESSES + 1):
            self._pad.back()
            if self._wait_until_games_quit(1, timeouts.TILE_FOCUS):
                report(what, 'PASS', f'{presses} press(es)')
                return
        unfocused = self.state().get('backs_without_focus', 0)
        report(what, 'FAIL', f'{MAX_PLAY_PRESSES} press(es): {unfocused} reached the game '
                             f'without the keyboard focus — {self._who_has_the_focus()}')
        raise ScenarioAborted('the game never quit to its launcher')

    def _wait_until_games_quit(self, count: int, timeout_s: float) -> bool:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if self.state().get('games_quit', 0) >= count:
                return True
            QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 50)
            time.sleep(0.1)
        return False

    def wait_game_gone_launcher_left(self) -> None:
        what = f'the game window gone, the {LAUNCHER_TITLE} still there'
        try:
            self._source.wait_for(
                lambda e: not find(e['stack'], app_id=APP_ID, fullscreen=True)
                and any(w['title'] == LAUNCHER_TITLE for w in find(e['stack'], app_id=APP_ID)),
                timeouts.EXIT, what)
        except TimeoutError as exc:
            report(what, 'FAIL', str(exc))
            raise ScenarioAborted('the game window never went, or took the launcher along') from exc
        report(what, 'PASS')

    def wait_fullscreen(self) -> dict:
        try:
            event = self._source.wait_for(
                lambda e: bool(find(e['stack'], app_id=APP_ID, fullscreen=True)),
                timeouts.APP_START, 'the fake game fullscreen')
        except TimeoutError as exc:
            report('game window fullscreen', 'FAIL', str(exc))
            raise ScenarioAborted('the fake game never took the screen') from exc
        window = find(event['stack'], app_id=APP_ID, fullscreen=True)[0]
        report('game window fullscreen', 'PASS', f'"{window["title"]}" pid={window["pid"]}')
        return window

    def wait_until_settled(self) -> None:
        wait_until_settled(self._source, APP_ID)

    def check_still_on_screen(self, what: str) -> None:
        check_app_keeps_screen(self._source, APP_ID, under=what)

    def close_from_the_home_menu(self) -> None:
        kd = self._session.kd
        shell.close_from_open_menu(kd, self._pad, about=self.name)
        self.expect_gone()
        shell.expect_home_view_restored(kd)

    def expect_gone(self) -> None:
        self._source.catch_up()
        still_up = bool(find(self._source.last_stack(), app_id=APP_ID))
        try:
            if still_up:
                self._source.wait_for(lambda e: not find(e['stack'], app_id=APP_ID),
                                      timeouts.EXIT, 'the fake game windows to go')
        except TimeoutError as exc:
            report('the game closed when asked', 'FAIL', str(exc))
            return
        report('the game closed when asked', 'PASS', 'its windows are gone')

    def shut_down(self) -> None:
        left = _pids_running(LAUNCH_ROLE) + _pids_running(TILE_ROLE)
        _terminate(left)
        state_file().unlink(missing_ok=True)
        mode_file().unlink(missing_ok=True)
        print(f'  fake game: {len(left)} process(es) closed' if left
              else '  fake game: nothing left running', flush=True)
