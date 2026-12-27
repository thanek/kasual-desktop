"""A page of our own in the web kiosk, which tells the run what the pad did to it."""

from __future__ import annotations

import json
import sys
import threading
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from PyQt6.QtCore import QCoreApplication, QEventLoop

from domain.catalog.web_kiosk import WINDOW_CLASS_VARIABLE, kiosk_window_class
from tests.behavioral.harness import processes, progress, timeouts
from tests.behavioral.harness.report import ScenarioAborted, report
from tests.behavioral.harness.pads import VirtualPad
from tests.behavioral.harness.product import REPO_ROOT
from tests.behavioral.harness.window_source import WindowSource, find

PORT = 47613
URL = f'http://127.0.0.1:{PORT}/'
TILE_ID = 'kiosk_page'
APP_ID = kiosk_window_class((URL,))
KIOSK_ARGUMENTS = ('--name', APP_ID)

_PAGE = Path(__file__).with_name('kiosk_page.html')
_POLL_MS = 50

FIRST_TILE = 'tile-0'
WALK = (('right', 'tile-1'), ('down', 'tile-4'), ('left', 'tile-3'), ('up', 'tile-0'))
TEXT_FIELD = 'field'
TO_THE_TEXT_FIELD = (('down', 'tile-3'), ('down', 'tile-6'), ('down', TEXT_FIELD))
PHRASE = 'test'
TYPING_THE_PHRASE = (
    (('right', 'right', 'right', 'right', 'confirm'), 't'),
    (('left', 'left', 'confirm'), 'te'),
    (('down', 'confirm'), 'tes'),
    (('up', 'right', 'right', 'right', 'confirm'), PHRASE),
)
SPACE_THEN_DELETE = ((('north',), f'{PHRASE} '), (('west',), PHRASE))
LB_SHIFTS_THE_LETTERS = (
    (('left_bumper', 'confirm'), f'{PHRASE}T'),
    (('left_bumper', 'confirm'), f'{PHRASE}Tt'),
)
SHIFT_TYPES_SYMBOLS = (
    (('left_bumper', 'up', 'confirm'), f'{PHRASE}Tt%'),
    (('right',) * 6 + ('confirm',), f'{PHRASE}Tt%_'),
    (('left_bumper', 'right', 'confirm'), f'{PHRASE}Tt%_='),
)
RIGHT_STICK_MOVES_THE_CARET = (
    (('right_stick_left',) * 3 + ('confirm',), f'{PHRASE}Tt=%_='),
    (('right_stick_right', 'west'), f'{PHRASE}Tt=_='),
)
NOTES = 'notes'
TO_THE_NOTES = (('down', TEXT_FIELD), ('down', NOTES))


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

    def latest(self) -> dict:
        return self.events[self._cursor - 1]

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


def lend_the_repos_extension(folder: Path) -> None:
    sys.path.insert(0, str(REPO_ROOT / 'packaging' / 'firefox-extension'))
    from build_xpi import build_tree
    from tests.behavioral.harness.marionette import Marionette
    try:
        firefox = Marionette(connect_within_s=timeouts.KIOSK_START)
        firefox.install_temporarily(build_tree(folder))
        firefox.close()
    except (OSError, RuntimeError) as exc:
        report('Firefox took the extension of this repo', 'FAIL', str(exc))
        raise ScenarioAborted('no extension to drive the page with') from exc
    report('Firefox took the extension of this repo', 'PASS', 'loaded for this run only, unsigned')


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


def _step(page: KioskPage, pad: VirtualPad, direction: str, expected: str, frames_before: int,
          walk: str) -> dict:
    getattr(pad, direction)()
    try:
        focus = _next_focus(page, timeouts.TILE_FOCUS, f'{direction} to focus {expected!r}')
    except TimeoutError as exc:
        report(walk, 'FAIL', f'{direction} moved the focus nowhere')
        raise ScenarioAborted('the page stopped reading the pad') from exc
    if focus['id'] != expected:
        report(walk, 'FAIL', f'{direction} focused {focus["id"]!r}, not {expected!r}')
        raise ScenarioAborted('the pad landed off its course')
    if focus['padFrames'] <= frames_before:
        report(walk, 'FAIL', f'{direction} moved the focus without a pad frame from Kasual Desktop')
        raise ScenarioAborted('the pad came another way than through Kasual Desktop')
    return focus


def _walk(page: KioskPage, pad: VirtualPad, start: dict, course: tuple, walk: str) -> dict:
    focus = start
    trail = [focus['id']]
    for direction, expected in course:
        focus = _step(page, pad, direction, expected, focus['padFrames'], walk)
        trail.append(focus['id'])
    report(walk, 'PASS', ' → '.join(trail))
    return focus


def walk_the_grid(page: KioskPage, pad: VirtualPad) -> None:
    focus = _prove_the_pad_arrives(page, pad)
    if focus['id'] != FIRST_TILE:
        report('walked the grid', 'FAIL', f'the first press focused {focus["id"]!r}, not {FIRST_TILE!r}')
        raise ScenarioAborted('the pad landed off its course')
    _walk(page, pad, focus, WALK, 'walked the grid')


def press_the_focused_tile(page: KioskPage, pad: VirtualPad) -> None:
    pad.confirm()
    try:
        click = page.wait_for(_is('click'), timeouts.TILE_FOCUS, 'A to click the focused tile')
    except TimeoutError:
        report('A pressed the focused tile', 'FAIL', 'no click reached the page')
        return
    status = 'PASS' if click['id'] == FIRST_TILE else 'FAIL'
    report('A pressed the focused tile', status, repr(click['id']))


def _press(pad: VirtualPad, presses: tuple[str, ...]) -> None:
    for press in presses:
        getattr(pad, press)()


def _next_input(page: KioskPage, expected: str) -> dict:
    return page.wait_for(_is('input'), timeouts.TILE_FOCUS, f'the text field to read {expected!r}')


def _type(page: KioskPage, pad: VirtualPad, typing: tuple, step: str, values: list[str],
          field: str = TEXT_FIELD) -> None:
    for presses, expected in typing:
        _press(pad, presses)
        try:
            typed = _next_input(page, expected)
        except TimeoutError as exc:
            report(step, 'FAIL', f'{" ".join(presses)} left the field at {values[-1]!r}')
            raise ScenarioAborted('the on-screen keyboard stopped typing') from exc
        values.append(typed['value'])
        if typed['id'] != field or typed['value'] != expected:
            report(step, 'FAIL', f'{" ".join(presses)} made {typed["id"]!r} read '
                                 f'{typed["value"]!r}, not {expected!r}')
            raise ScenarioAborted('the on-screen keyboard typed off its course')
    report(step, 'PASS', ' → '.join(repr(value) for value in values))


def _open_the_keyboard(page: KioskPage, pad: VirtualPad) -> str:
    presses, expected = TYPING_THE_PHRASE[0]
    pad.confirm()
    _press(pad, presses)
    try:
        typed = _next_input(page, expected)
    except TimeoutError as exc:
        report('A opened the on-screen keyboard', 'FAIL', 'nothing typed into the text field')
        raise ScenarioAborted('no on-screen keyboard over the text field') from exc
    if typed['value'] != expected:
        report('A opened the on-screen keyboard', 'FAIL',
               f'the first key typed {typed["value"]!r}, not {expected!r}')
        raise ScenarioAborted('the on-screen keyboard typed off its course')
    report('A opened the on-screen keyboard', 'PASS', f'the first key typed {expected!r}')
    return typed['value']


def type_into_the_text_field(page: KioskPage, pad: VirtualPad) -> None:
    _walk(page, pad, page.latest(), TO_THE_TEXT_FIELD, 'walked to the text field')
    first = _open_the_keyboard(page, pad)
    _type(page, pad, TYPING_THE_PHRASE[1:], f'typed {PHRASE!r} on the on-screen keyboard', [first])
    _type(page, pad, SPACE_THEN_DELETE, 'Y typed a space and X deleted it', [PHRASE])
    _type(page, pad, LB_SHIFTS_THE_LETTERS, 'LB switched to capitals and back', [PHRASE])
    _type(page, pad, SHIFT_TYPES_SYMBOLS, 'Shift turned digits and punctuation into symbols',
          [LB_SHIFTS_THE_LETTERS[-1][1]])
    _type(page, pad, RIGHT_STICK_MOVES_THE_CARET, 'the right stick moved the caret',
          [SHIFT_TYPES_SYMBOLS[-1][1]])


def close_the_keyboard(page: KioskPage, pad: VirtualPad) -> None:
    field = page.latest()
    pad.back()
    pad.up()
    try:
        focus = _next_focus(page, timeouts.TILE_FOCUS, 'up to move the focus off the text field')
    except TimeoutError:
        report('B closed the on-screen keyboard', 'FAIL',
               'up after B moved no focus — the keyboard took it')
        return
    if focus['padFrames'] <= field['padFrames']:
        report('B closed the on-screen keyboard', 'FAIL',
               'the focus moved without a pad frame from Kasual Desktop')
        return
    report('B closed the on-screen keyboard', 'PASS', f'up moved the focus to {focus["id"]!r}')


def _notes_as_loaded(page: KioskPage) -> str:
    return next(event['notes'] for event in page.events if event['event'] == 'loaded')


def _typing_across_the_lines(notes: str) -> tuple:
    first, _long, last = notes.split('\n')
    on_the_long_line = len(first) + 1 + len(last)
    spaced = f'{notes[:on_the_long_line]} {notes[on_the_long_line:]}'
    return (
        (('right_stick_up', 'north'), spaced),
        (('right_stick_down', 'north'), f'{spaced} '),
        (('west',), spaced),
    )


def type_across_the_lines_of_a_long_text(page: KioskPage, pad: VirtualPad) -> None:
    notes = _notes_as_loaded(page)
    _walk(page, pad, page.latest(), TO_THE_NOTES, 'walked to the text area')
    pad.confirm()
    _type(page, pad, _typing_across_the_lines(notes),
          'the right stick moved the caret between the lines of a long text', [notes], field=NOTES)


def finish_typing_with_rt(page: KioskPage, pad: VirtualPad) -> None:
    notes = page.latest()
    pad.right_trigger()
    pad.up()
    try:
        focus = _next_focus(page, timeouts.TILE_FOCUS, 'up to move the focus off the text area')
    except TimeoutError:
        report('RT finished typing', 'FAIL', 'up after RT moved no focus — the keyboard is still open')
        return
    if focus['padFrames'] <= notes['padFrames']:
        report('RT finished typing', 'FAIL', 'the focus moved without a pad frame from Kasual Desktop')
        return
    status = 'PASS' if focus['id'] == TEXT_FIELD else 'FAIL'
    report('RT finished typing', status, f'up moved the focus to {focus["id"]!r}')


def _kiosk_pids() -> list[int]:
    if sys.platform == 'win32':
        return [pid for pid in processes.named('firefox') if _is_the_kiosk(pid)]
    return processes.running_with(*KIOSK_ARGUMENTS)


def _is_the_kiosk(pid: int) -> bool:
    import psutil
    try:
        return processes.environment(pid).get(WINDOW_CLASS_VARIABLE) == APP_ID
    except psutil.Error:
        return False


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
    for end in (processes.ask_to_exit, processes.force_to_exit):
        pids = _kiosk_pids()
        if not pids:
            return
        print(f'  kiosk Firefox ({pids}) still up — closing it', flush=True)
        for pid in pids:
            end(pid)
        deadline = time.monotonic() + timeouts.EXIT
        while kiosk_running() and time.monotonic() < deadline:
            time.sleep(0.2)
