"""A page of our own in the VOD kiosk, which tells the run what the pad did to it."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import threading
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from PyQt6.QtCore import QCoreApplication, QEventLoop

from tests.behavioral.harness import progress, timeouts
from tests.behavioral.harness.report import ScenarioAborted, report
from tests.behavioral.harness.virtual_pad import VirtualPad
from tests.behavioral.harness.window_source import WindowSource, find

PORT = 47613
URL = f'http://127.0.0.1:{PORT}/'
TILE_ID = 'kiosk_page'
APP_ID = 'kasual-vod'
KIOSK_COMMAND_LINE = f'--name {APP_ID}'

_PAGE = Path(__file__).with_name('kiosk_page.html')
_POLL_MS = 50

FIRST_TILE = 'tile-0'
WALK = (('right', 'tile-1'), ('down', 'tile-4'), ('left', 'tile-3'), ('up', 'tile-0'))


def _handler_reporting_to(events: list[dict]) -> type[BaseHTTPRequestHandler]:
    page = _PAGE.read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(page)))
            self.end_headers()
            self.wfile.write(page)

        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers['Content-Length']))
            events.append({'received_at': time.time(), **json.loads(body)})
            self.send_response(204)
            self.end_headers()

        def log_message(self, *_args) -> None:
            pass

    return Handler


class KioskPage:
    def __init__(self) -> None:
        self.events: list[dict] = []
        self._cursor = 0
        try:
            self._server = HTTPServer(('127.0.0.1', PORT), _handler_reporting_to(self.events))
        except OSError as exc:
            report('test page served', 'FAIL', f'{URL}: {exc}')
            raise ScenarioAborted(f'port {PORT} is taken — the kiosk tile points at it') from exc
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        report('test page served', 'PASS', URL)

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()

    def wait_for(self, predicate: Callable[[dict], bool], timeout_s: float,
                 description: str) -> dict:
        deadline = time.monotonic() + timeout_s
        with progress.waiting(description, timeout_s) as bar:
            while True:
                while self._cursor < len(self.events):
                    event = self.events[self._cursor]
                    self._cursor += 1
                    if predicate(event):
                        return event
                if time.monotonic() >= deadline:
                    raise TimeoutError(f'timed out after {timeout_s}s waiting for: {description}')
                bar.tick()
                QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, _POLL_MS)
                time.sleep(_POLL_MS / 1000)


def _is(kind: str) -> Callable[[dict], bool]:
    return lambda event: event['event'] == kind


def _kiosk_windows(stack: list[dict]) -> list[dict]:
    return find(stack, app_id=APP_ID)


def expect_kiosk_window(windows: WindowSource) -> None:
    try:
        windows.wait_for(lambda e: bool(find(e['stack'], app_id=APP_ID, fullscreen=True)),
                         timeouts.KIOSK_START, f'a fullscreen {APP_ID} window')
    except TimeoutError as exc:
        seen = _kiosk_windows(windows.last_stack())
        report('Firefox up in kiosk mode', 'FAIL',
               f'{APP_ID} windows: {seen or "none"}')
        raise ScenarioAborted('the kiosk never took the screen') from exc
    report('Firefox up in kiosk mode', 'PASS', f'a fullscreen {APP_ID} window')


def expect_the_extension(page: KioskPage) -> dict:
    try:
        event = page.wait_for(_is('kasual-desktop'), timeouts.KIOSK_START,
                              'the Kasual Desktop Pad extension on the test page')
    except TimeoutError as exc:
        loads = sum(1 for event in page.events if event['event'] == 'loaded')
        report('the extension took the test page', 'FAIL',
               f'the page loaded {loads} time(s), the extension never showed — is it '
               'installed from this repo, and does the bridge see KD_TEST_API=1?')
        raise ScenarioAborted('no extension on the test page') from exc
    report('the extension took the test page', 'PASS')
    status = 'PASS' if event['kiosk'] else 'FAIL'
    report('the page is shown in kiosk mode', status, f'(display-mode: fullscreen) = {event["kiosk"]}')
    return event


def expect_the_pad_from_kasual_desktop(page: KioskPage, first: dict) -> None:
    if first['feedsThePad']:
        report('Kasual Desktop feeds the pad to the page', 'PASS', 'from the first word of the bridge')
        return
    try:
        page.wait_for(lambda e: _is('kasual-desktop')(e) and e['feedsThePad'], timeouts.CEDE,
                      'Kasual Desktop to feed the pad over the bridge')
    except TimeoutError as exc:
        report('Kasual Desktop feeds the pad to the page', 'FAIL',
               'the bridge attached, but Kasual Desktop does not count the kiosk as its tile')
        raise ScenarioAborted('the page would read the pad through the Gamepad API instead') from exc
    report('Kasual Desktop feeds the pad to the page', 'PASS')


def _next_focus(page: KioskPage, timeout_s: float, description: str) -> dict:
    return page.wait_for(_is('focus'), timeout_s, description)


def _prove_the_pad_arrives(page: KioskPage, pad: VirtualPad) -> dict:
    deadline = time.monotonic() + timeouts.APP_START
    presses = 0
    while time.monotonic() < deadline:
        presses += 1
        pad.right()
        try:
            focus = _next_focus(page, timeouts.TILE_FOCUS, 'the first press to focus a tile')
        except TimeoutError:
            continue
        report('the pad reaches the page', 'PASS',
               f'{focus["id"]!r} focused after {presses} press(es), '
               f'{focus["padFrames"]} pad frame(s) from Kasual Desktop')
        return focus
    report('the pad reaches the page', 'FAIL',
           f'nothing focused: {presses} press(es) over {timeouts.APP_START:.0f}s')
    raise ScenarioAborted('the page is not reading the pad')


def _step(page: KioskPage, pad: VirtualPad, direction: str, expected: str, frames_before: int) -> dict:
    getattr(pad, direction)()
    try:
        focus = _next_focus(page, timeouts.TILE_FOCUS, f'{direction} to focus {expected!r}')
    except TimeoutError as exc:
        report('walked the grid', 'FAIL', f'{direction} moved the focus nowhere')
        raise ScenarioAborted('the page stopped reading the pad') from exc
    if focus['id'] != expected:
        report('walked the grid', 'FAIL', f'{direction} focused {focus["id"]!r}, not {expected!r}')
        raise ScenarioAborted('the pad landed off its course')
    if focus['padFrames'] <= frames_before:
        report('walked the grid', 'FAIL', f'{direction} moved the focus without a pad frame from Kasual Desktop')
        raise ScenarioAborted('the pad came another way than through Kasual Desktop')
    return focus


def walk_the_grid(page: KioskPage, pad: VirtualPad) -> None:
    focus = _prove_the_pad_arrives(page, pad)
    if focus['id'] != FIRST_TILE:
        report('walked the grid', 'FAIL', f'the first press focused {focus["id"]!r}, not {FIRST_TILE!r}')
        raise ScenarioAborted('the pad landed off its course')
    trail = [focus['id']]
    for direction, expected in WALK:
        focus = _step(page, pad, direction, expected, focus['padFrames'])
        trail.append(focus['id'])
    report('walked the grid', 'PASS', ' → '.join(trail))


def press_the_focused_tile(page: KioskPage, pad: VirtualPad) -> None:
    pad.confirm()
    try:
        click = page.wait_for(_is('click'), timeouts.TILE_FOCUS, 'A to click the focused tile')
    except TimeoutError:
        report('A pressed the focused tile', 'FAIL', 'no click reached the page')
        return
    status = 'PASS' if click['id'] == FIRST_TILE else 'FAIL'
    report('A pressed the focused tile', status, repr(click['id']))


def _kiosk_pids() -> list[int]:
    found = subprocess.run(['pgrep', '-f', '--', KIOSK_COMMAND_LINE],
                           capture_output=True, text=True).stdout
    return [int(pid) for pid in found.split()]


def kiosk_running() -> bool:
    return bool(_kiosk_pids())


def expect_kiosk_gone(windows: WindowSource) -> None:
    try:
        windows.wait_for(lambda e: not _kiosk_windows(e['stack']), timeouts.EXIT,
                         f'the {APP_ID} window gone')
    except TimeoutError:
        report('the kiosk closed', 'FAIL', 'its window is still up')
        return
    deadline = time.monotonic() + timeouts.EXIT
    while kiosk_running() and time.monotonic() < deadline:
        time.sleep(0.2)
    if kiosk_running():
        report('the kiosk closed', 'FAIL', f'window gone, but Firefox is still running: {_kiosk_pids()}')
        return
    report('the kiosk closed', 'PASS', 'window and process gone')


def shut_down_kiosk() -> None:
    for sig in (signal.SIGTERM, signal.SIGKILL):
        pids = _kiosk_pids()
        if not pids:
            return
        print(f'  kiosk Firefox ({pids}) still up — closing it', flush=True)
        for pid in pids:
            try:
                os.kill(pid, sig)
            except ProcessLookupError:
                pass
        deadline = time.monotonic() + timeouts.EXIT
        while kiosk_running() and time.monotonic() < deadline:
            time.sleep(0.2)
