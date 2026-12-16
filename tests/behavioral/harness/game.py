"""A Steam game as the compositor sees it: its windows, its processes, its way out.

There is no introspecting a game — it is a black box committing buffers — so the
whole of its identity here is the `steam_app_<appid>` app id its toplevels carry,
and the only proof of life is a window that goes fullscreen.

Constructing a SteamGame registers its shutdown with the session, so a scenario
that dies halfway still leaves no game on the screen for the next run.
"""

from __future__ import annotations

import os
import re
import signal
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from PyQt6.QtCore import QCoreApplication, QEventLoop

from infrastructure.common.catalog.vdf import parse_vdf
from tests.behavioral.harness import progress, timeouts
from tests.behavioral.harness.report import ScenarioAborted, report
from tests.behavioral.harness.window_source import find

if TYPE_CHECKING:
    from tests.behavioral.harness.session import Session


HUD_ENV = {'MANGOHUD': '1'}

STEAM_DIR = Path.home() / '.local' / 'share' / 'Steam'
SHARED_STEAM_CLAIM = '/usr/local/sbin/kd-steam-claim'

def process_environ(pid: int) -> dict[str, str] | None:
    """The environment *pid* was started with, or None when it cannot be read."""
    try:
        with open(f'/proc/{pid}/environ', 'rb') as environ:
            raw = environ.read()
    except OSError:
        return None
    entries = (e.decode('utf-8', 'replace') for e in raw.split(b'\0') if e)
    return dict(e.split('=', 1) for e in entries if '=' in e)


def carries_hud(environ: dict[str, str]) -> bool:
    return ('DISABLE_MANGOHUD' not in environ
            and environ.get('MANGOHUD', '') not in ('', '0'))


_REMAP_BLINK_S = 2.0


class _GoneForGood:
    def __init__(self) -> None:
        self._missing_since: float | None = None

    def settled(self, missing: bool) -> bool:
        if not missing:
            self._missing_since = None
            return False
        if self._missing_since is None:
            self._missing_since = time.monotonic()
        return time.monotonic() - self._missing_since >= _REMAP_BLINK_S


class SteamGame:
    def __init__(self, session: Session, appid: str) -> None:
        self.appid = appid
        self.app_id = f'steam_app_{appid}'
        self._source = session.windows
        self._pad = session.pad
        self._pids: set[int] = set()
        # Windows already up belong to an earlier run: a leftover launcher would
        # match instantly, and the run would assert against a KD that has not even
        # been asked to leave yet.
        self._stale = self._window_ids()
        if self._stale:
            report('no leftover game windows', 'WARN',
                   f'{len(self._stale)} window(s) from an earlier run — ignoring them')
        self._end_a_leftover_launch()
        session.add_cleanup(self.shut_down)

    def _end_a_leftover_launch(self) -> None:
        leftover = _launch_tree(self.appid)
        if not leftover:
            return
        left = _terminate_all(leftover)
        report('no leftover game processes', 'WARN',
               f'{len(leftover)} process(es) of an earlier launch — '
               f'{"closed" if not left else f"still running: {sorted(left)}"}')

    # ── the game's windows ───────────────────────────────────────────────────

    def _windows(self, stack: list[dict], *, fullscreen: bool) -> list[dict]:
        return find(stack, app_id=self.app_id, fullscreen=fullscreen)

    def _window_ids(self) -> set[str]:
        return {w['id'] for w in find(self._source.last_stack(), app_id=self.app_id)}

    def _fresh(self, stack: list[dict], *, fullscreen: bool | None = None) -> list[dict]:
        return [w for w in find(stack, app_id=self.app_id, fullscreen=fullscreen)
                if w['id'] not in self._stale]

    def launched(self, timeout_s: float) -> bool:
        """Whether the game opens a window on its own within *timeout_s* — the tile's
        launch carrying through a cold Steam, as opposed to needing a push from its UI."""
        if self._fresh(self._source.last_stack()):
            return True
        try:
            self._source.wait_for(lambda e: bool(self._fresh(e['stack'])),
                                  timeout_s, 'the game to launch on its own')
            return True
        except TimeoutError:
            return False

    def expect_launch_dropped(self) -> None:
        running = _pids_matching(f'/reaper SteamLaunch AppId={self.appid} ')
        if running:
            report('the cold start dropped the launch', 'FAIL',
                   f'it did not: Steam runs the game (pid {running[0]}), which has drawn no '
                   f'window — read the game\'s own logs (for The Witcher 3: REDlauncher.log '
                   f'in the Proton prefix)')
            raise ScenarioAborted('the game runs without a window')
        report('the cold start dropped the launch', 'INFO',
               f'Steam runs nothing for app {self.appid}')

    def _plain_with_pid(self, stack: list[dict]) -> list[dict]:
        return [w for w in self._fresh(stack, fullscreen=False) if w['pid']]

    def wait_plain_window(self, what: str,
                          timeout_s: float | None = None) -> dict | None:
        try:
            event = self._source.wait_for(
                lambda e: bool(self._plain_with_pid(e['stack'])),
                timeout_s or timeouts.LAUNCHER,
                f'non-fullscreen game toplevel ({what})')
        except TimeoutError as exc:
            report(f'{what} mapped', 'FAIL', str(exc))
            return None
        window = self._plain_with_pid(event['stack'])[0]
        report(f'{what} mapped', 'PASS',
               f'"{window["title"]}" ({window["app_id"]})')
        return window

    def wait_fullscreen(self) -> dict:
        stack = self._source.last_stack()
        if not self._windows(stack, fullscreen=True):
            # The long budget is for shader compilation, which runs with a window
            # already up; no window of the game at all means Steam never started it.
            if not self._fresh(stack):
                try:
                    self._source.wait_for(
                        lambda e: bool(self._fresh(e['stack'])),
                        timeouts.GAME_LAUNCH, 'the game to open a window')
                except TimeoutError as exc:
                    report('game window fullscreen', 'FAIL', str(exc))
                    raise ScenarioAborted('the game never launched') from exc
            try:
                event = self._source.wait_for(
                    lambda e: bool(self._windows(e['stack'], fullscreen=True)),
                    timeouts.GAME_FULLSCREEN, 'fullscreen game window')
            except TimeoutError as exc:
                report('game window fullscreen', 'FAIL', str(exc))
                raise ScenarioAborted('the game never took the screen') from exc
            stack = event['stack']
        window = self._windows(stack, fullscreen=True)[0]
        self._pids.add(window['pid'])
        report('game window fullscreen', 'PASS',
               f'"{window["title"]}" pid={window["pid"]}')
        return window

    def check_still_on_screen(self, what: str) -> None:
        """A surface that takes the *focus* takes the game with it — a fullscreen Wine
        window minimizes itself on focus loss — and KD's own state cannot see that.
        """
        # No minimize concept outside KWin and Mutter; there the window simply goes.
        def gone(event: dict) -> bool:
            window = next(iter(self._fresh(event['stack'], fullscreen=True)), None)
            return (window is None or window.get('minimized', False)
                    or not window['focused'])

        self._source.catch_up()
        now = {'stack': self._source.last_stack()}
        try:
            event = now if gone(now) else self._source.wait_for(
                gone, timeouts.STILL_ON_SCREEN,
                f'nothing to happen to the game under the {what}')
        except TimeoutError:
            report(f'the game holds the screen under the {what}', 'PASS')
            return
        window = next(iter(self._fresh(event['stack'], fullscreen=True)), None)
        report(f'the game holds the screen under the {what}', 'FAIL',
               'its fullscreen window is gone' if window is None else
               f'minimized={window.get("minimized")} focused={window["focused"]} — '
               f'{self._who_took_the_focus(event["stack"], window)}')

    def _who_took_the_focus(self, stack: list[dict], game_window: dict) -> str:
        def takers(stack: list[dict]) -> list[dict]:
            return [w for w in stack if w['focused'] and w['id'] != game_window['id']]

        if not takers(stack):
            try:
                stack = self._source.wait_for(
                    lambda e: bool(takers(e['stack'])), timeouts.FOCUS_LANDS,
                    'the focus to land on another window')['stack']
            except TimeoutError:
                return 'no other window has the focus — did a KD surface take it?'
        taker = takers(stack)[0]
        name = f'"{taker["title"]}" ({taker["app_id"]}, pid {taker["pid"] or "unknown"})'
        if self._is_second_copy(taker, game_window):
            return f'{name} took the focus: the launcher started a second copy of the game'
        return f'{name} took the focus'

    def _is_second_copy(self, window: dict, game_window: dict) -> bool:
        return (window['app_id'] == self.app_id
                and window['pid'] != game_window['pid']
                and window['title'].startswith(game_window['title']))

    def _games_own(self, stack: list[dict]) -> list[dict]:
        return [w for w in self._fresh(stack) if w['pid'] in self._pids]

    def expect_gone(self) -> None:
        self._source.catch_up()
        if self._games_own(self._source.last_stack()):
            try:
                self._source.wait_for(lambda e: not self._games_own(e['stack']),
                                      timeouts.GAME_EXIT, 'the game to close')
            except TimeoutError as exc:
                report('the game closed when asked', 'FAIL', str(exc))
                return
        report('the game closed when asked', 'PASS', 'its windows are gone')

        alive = [pid for pid in sorted(self._pids) if pid and not _await_exit(
            lambda pid=pid: not os.path.isdir(f'/proc/{pid}'), timeouts.EXIT)]
        if alive:
            report('the game process ended', 'FAIL',
                   f'still in /proc: {alive} — the window went, the process did not')
        else:
            report('the game process ended', 'PASS')

    def check_process(self, window: dict) -> None:
        pid = window['pid']
        if pid and os.path.isdir(f'/proc/{pid}'):
            report('game process alive', 'PASS', f'pid {pid}')
        else:
            report('game process alive', 'FAIL', f'pid {pid} not in /proc')

    def check_hud_attached(self, window: dict) -> None:
        environ = self._environ_or_warn(window['pid'], 'the HUD is loaded into the game')
        if environ is None:
            return
        if carries_hud(environ):
            report('the HUD is loaded into the game', 'PASS',
                   f'MANGOHUD={environ["MANGOHUD"]} in the game\'s environment')
            return
        report('the HUD is loaded into the game', 'FAIL',
               'no MANGOHUD in the game\'s environment — MangoHud\'s Vulkan layer '
               'never loaded, so nothing can put the overlay on screen and KD does '
               'not offer the toggle. Whoever started this game did not carry the '
               'variable: a Steam client warmed up without it starts every game '
               'without it.')

    def check_hud_not_overridden(self, window: dict) -> None:
        """MANGOHUD_CONFIG in the game's environment overrides MangoHud's config file —
        the very file KD's HUD toggle writes. Steam's per-game FPS limit sets it, and
        the toggle then flips a file nobody reads: it looks like it worked, and nothing
        happens on screen.
        """
        environ = self._environ_or_warn(window['pid'],
                                        'nothing overrides the HUD config')
        if environ is None:
            return

        override = environ.get('MANGOHUD_CONFIG')
        if override is None:
            report('nothing overrides the HUD config', 'PASS',
                   'no MANGOHUD_CONFIG in the game\'s environment')
            return
        report('nothing overrides the HUD config', 'FAIL',
               f'the game runs with MANGOHUD_CONFIG={override} — it shadows '
               'MangoHud.conf, so KD\'s toggle writes a file the game never reads '
               '(Steam\'s per-game FPS limit sets this)')

    def _environ_or_warn(self, pid: int, check: str) -> dict[str, str] | None:
        environ = process_environ(pid)
        if environ is None:
            report(check, 'WARN', f'could not read the environment of pid {pid}')
        return environ

    # ── a launcher that waits to be used ─────────────────────────────────────

    def activate_launcher(self, what: str, launcher: dict, game_executable: str,
                          max_presses: int = 6, settle_s: float = 8.0) -> None:
        presses = 0
        next_press = 0.0
        gone = _GoneForGood()
        deadline = time.monotonic() + timeouts.HANDOVER
        with progress.waiting(f'the {what} handing over to the game',
                              timeouts.HANDOVER) as bar:
            while time.monotonic() < deadline:
                stack = self._source.last_stack()
                launcher_up = self._launcher_up(stack, launcher)
                game_has_the_screen = bool(self._windows(stack, fullscreen=True))
                if game_has_the_screen or gone.settled(not launcher_up):
                    report(f'"Play" activated on the {what}', 'PASS',
                           f'{presses} press(es) of A')
                    return
                press_is_due = presses < max_presses and time.monotonic() >= next_press
                if launcher_up and press_is_due and not windows_program_runs(game_executable):
                    self._pad.confirm()
                    presses += 1
                    next_press = time.monotonic() + settle_s
                bar.tick()
                QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 50)
                time.sleep(0.2)

        report(f'"Play" activated on the {what}', 'FAIL',
               f'{presses} press(es) of A, the {what} is still on the screen')
        raise ScenarioAborted(f'the {what} never handed over to the game')

    def _launcher_up(self, stack: list[dict], launcher: dict) -> bool:
        return any(w['pid'] == launcher['pid']
                   for w in find(stack, app_id=self.app_id))

    # ── teardown ─────────────────────────────────────────────────────────────

    def shut_down(self) -> None:
        """Close the game and Steam. Deliberately unasserted: leaving an app the way
        a user does is its own scenario, not a coda to this one."""
        # A launcher is its own process and outlives the game, so every process
        # owning a window of this class has to go — not just the game's.
        pids = self._pids | {w['pid'] for w
                             in find(self._source.last_stack(), app_id=self.app_id)
                             if w['pid']}
        for pid in sorted(p for p in pids if p and os.path.isdir(f'/proc/{p}')):
            closed = _terminate(pid)
            print(f'  game process (pid {pid}) '
                  f'{"closed" if closed else "still running"}', flush=True)
        self._end_the_launch()
        shut_down_steam()

    def _end_the_launch(self) -> None:
        tree = _launch_tree(self.appid)
        if not tree:
            return
        left = _terminate_all(tree)
        print(f'  launch of app {self.appid}: {len(tree)} process(es) '
              f'{"closed" if not left else f"closed, still running: {sorted(left)}"}',
              flush=True)


def claim_shared_steam() -> None:
    shared = STEAM_DIR.is_symlink() and os.access(SHARED_STEAM_CLAIM, os.X_OK)
    if shared and not os.access(STEAM_DIR, os.W_OK):
        subprocess.run(['sudo', '-n', SHARED_STEAM_CLAIM], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, check=False)


def hud_configured() -> bool:
    from infrastructure.linux.hud.mangohud import MangoHudControl
    return MangoHudControl().is_available()


def warm_up_steam(hud: bool) -> None:
    """Start Steam and wait for it to log in, so a tile's steam://rungameid runs the game.

    A cold Steam started by that URL comes up in Big Picture and swallows the request;
    an already-running one runs the game. `-silent` keeps it off the screen, so KD holds
    the Home view while it warms.

    The client is given the HUD's environment because it, not the `steam://` forwarder
    KD spawns, is what starts the game.

    Waiting on the *logon* rather than on a process is what makes the run mean what it
    says: steamwebhelper is up within a second, while the client is still on its login
    screen queueing the request for another twenty.
    """
    already_running = not _steam_gone()
    logon = _ConnectionLog(running=already_running)
    if already_running and hud:
        _check_client_carries_hud()
    elif not already_running:
        subprocess.Popen(['steam', '-silent'], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True,
                         env={**os.environ, **(HUD_ENV if hud else {})})
    deadline = time.monotonic() + timeouts.STEAM_UI
    with progress.waiting('Steam warming up in the background', timeouts.STEAM_UI) as bar:
        while time.monotonic() < deadline:
            if logon.logged_on():
                report('Steam warmed up in the background', 'PASS',
                       'logged in, off the screen')
                return
            bar.tick()
            QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 50)
            time.sleep(0.5)
    report('Steam warmed up in the background', 'WARN',
           'the client never logged in — launching the tile anyway')


def expect_steam_gone() -> None:
    if _await_exit(_steam_gone, timeouts.EXIT):
        report('Steam ended when asked', 'PASS', 'no steam or steamwebhelper left')
        return
    left = {name: _pids_of(name) for name in STEAM_PROCESSES if _pids_of(name)}
    report('Steam ended when asked', 'FAIL', f'still running: {left}')


def _check_client_carries_hud() -> None:
    pids = _pids_of('steam')
    environ = process_environ(pids[0]) if pids else None
    if environ is None or carries_hud(environ):
        return
    report('the warm Steam client carries the HUD environment', 'WARN',
           'this client was started before the run, without MANGOHUD — the games it '
           'starts load no MangoHud layer, so the HUD checks below will fail. Shut '
           'Steam down and run again to have the harness start it.')


class _ConnectionLog:
    """Steam's own record of the logon — the one readout of "the client is ready" that
    neither the UI language nor `-silent` can take away.

    A client this run starts is read from what it appends from here on, so a logon left
    behind by an earlier run cannot pass for this one's.
    """

    PATH  = os.path.expanduser('~/.steam/steam/logs/connection_log.txt')
    STATE = re.compile(r'^\[[^]]*\] \[([^,\]]+)')
    TAIL  = 64 * 1024

    def __init__(self, *, running: bool = False) -> None:
        size = self._size()
        self._offset = max(0, size - self.TAIL) if running else size

    def logged_on(self) -> bool:
        if _steam_gone():
            return False
        if self._size() < self._offset:      # Steam truncated the log on start-up
            self._offset = 0
        try:
            with open(self.PATH, 'rb') as log:
                log.seek(self._offset)
                appended = log.read().decode('utf-8', 'replace')
        except OSError:
            return False
        states = [self.STATE.match(line) for line in appended.splitlines()]
        return next((m.group(1) for m in reversed(states) if m), '') == 'Logged On'

    def _size(self) -> int:
        try:
            return os.path.getsize(self.PATH)
        except OSError:
            return 0


def _await_exit(is_gone: Callable[[], bool], timeout_s: float) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if is_gone():
            return True
        time.sleep(0.5)
    return is_gone()


def _launch_tree(appid: str) -> set[int]:
    roots = set(_pids_matching(f'/reaper SteamLaunch AppId={appid} ')) - _own_ancestry()
    children: dict[int, list[int]] = {}
    for entry in os.listdir('/proc'):
        if not entry.isdigit():
            continue
        try:
            with open(f'/proc/{entry}/stat') as stat:
                parent = int(stat.read().rsplit(')', 1)[1].split()[1])
        except (OSError, IndexError, ValueError):
            continue
        children.setdefault(parent, []).append(int(entry))
    tree, pending = set(), list(roots)
    while pending:
        pid = pending.pop()
        if pid not in tree:
            tree.add(pid)
            pending.extend(children.get(pid, ()))
    return tree


def _running(pid: int) -> bool:
    try:
        with open(f'/proc/{pid}/stat') as stat:
            return stat.read().rsplit(')', 1)[1].split()[0] != 'Z'
    except (OSError, IndexError):
        return False


def _own_ancestry() -> set[int]:
    ancestry, pid = set(), os.getpid()
    while pid > 1 and pid not in ancestry:
        ancestry.add(pid)
        try:
            with open(f'/proc/{pid}/stat') as stat:
                pid = int(stat.read().rsplit(')', 1)[1].split()[1])
        except (OSError, IndexError, ValueError):
            break
    return ancestry


def _terminate_all(pids: set[int]) -> set[int]:
    def alive() -> set[int]:
        return {pid for pid in pids if _running(pid)}

    for sig in (signal.SIGTERM, signal.SIGKILL):
        for pid in alive():
            try:
                os.kill(pid, sig)
            except ProcessLookupError:
                pass
        if _await_exit(lambda: not alive(), timeouts.EXIT):
            return set()
    return alive()


def _terminate(pid: int) -> bool:
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.kill(pid, sig)
        except ProcessLookupError:
            return True
        if _await_exit(lambda: not os.path.isdir(f'/proc/{pid}'), timeouts.EXIT):
            return True
    return False


# steamwebhelper owns Big Picture's window and its debug port, and outlives the client.
STEAM_PROCESSES = ('steam', 'steamwebhelper')


def _steam_gone() -> bool:
    return not any(_pids_of(name) for name in STEAM_PROCESSES)


def shut_down_steam() -> None:
    """`steam -shutdown` on a dead Steam starts one: /usr/bin/steam execs the client
    whatever the argument."""
    if _steam_gone():
        print('  steam already gone', flush=True)
        return
    subprocess.run(['steam', '-shutdown'], stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, check=False)
    if _await_exit(_steam_gone, timeouts.EXIT):
        print('  steam shut down', flush=True)
        return

    for name in STEAM_PROCESSES:
        for pid in _pids_of(name):
            _terminate(pid)
    print(f'  steam {"killed" if _steam_gone() else "still running"}', flush=True)


def _pids_matching(command_line: str) -> list[int]:
    found = subprocess.run(['pgrep', '-f', command_line], capture_output=True, text=True)
    return [int(line) for line in found.stdout.split()]


def steam_prefixes(appid: str) -> list[Path]:
    folders = parse_vdf((STEAM_DIR / 'steamapps' / 'libraryfolders.vdf').read_text())
    libraries = [Path(folder['path']) for folder in folders['libraryfolders'].values()]
    prefixes = [library / 'steamapps' / 'compatdata' / appid for library in libraries]
    return [prefix for prefix in prefixes if prefix.is_dir()]


def windows_program_runs(executable: str) -> bool:
    return bool(_pids_matching(rf'\\{re.escape(executable)}( |$)'))


def _pids_of(process: str) -> list[int]:
    found = subprocess.run(['pgrep', '-x', process], capture_output=True, text=True)
    return [int(line) for line in found.stdout.split()]
