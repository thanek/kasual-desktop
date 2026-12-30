"""The File Browser's own test API — where it is, and what its cursor is on.

The browser's window title never changes, so from the outside one folder looks like
any other: without this, "I navigated the folders" could only ever mean "I pressed
some buttons at it". It is published only under KD_TEST_API=1, which the browser
inherits from the Kasual Desktop that launches it.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time

from collections.abc import Callable
from pathlib import Path

from PyQt6.QtCore import QCoreApplication, QEventLoop
from PyQt6.QtGui import QColor, QImage

from tests.behavioral.harness import processes, timeouts, user_folders
from tests.behavioral.harness.kd_transport import KasualDesktopUnavailable, build_transport
from tests.behavioral.harness.report import ScenarioAborted, report
from tests.behavioral.harness.pads import VirtualPad

APP_ID = 'pythonw' if sys.platform == 'win32' else 'kasual-file-browser'

MAX_ENTRIES_WALKED = 40
TEXT_FILES_FILLING_A_FEW_ROWS_WITHOUT_SCROLLING = 12
PICTURE = '98.png'
VIDEO = '99.webm'
_SAMPLE_VIDEO = Path(__file__).parents[1] / 'samples' / 'video.webm'
_SORTS_NEAR_THE_TOP = '0 Kasual Desktop test '


class FileBrowserUnavailable(RuntimeError):
    pass


class FileBrowserClient:
    def __init__(self) -> None:
        self._transport = build_transport(
            'org.consoledesktop.FileBrowser', '/Browser', 'kasual-file-browser-test-api')
        self.history: list[dict] = []

    def snapshot(self) -> dict:
        try:
            snapshot = json.loads(self._transport.ask('Snapshot'))
        except KasualDesktopUnavailable as error:
            raise FileBrowserUnavailable(str(error)) from error
        self.history.append({'at': time.time(), **snapshot})
        return snapshot

    def shows(self, name: str) -> bool:
        try:
            return json.loads(self._transport.ask('Shows', name))
        except KasualDesktopUnavailable as error:
            raise FileBrowserUnavailable(str(error)) from error

    def wait_until(self, predicate: Callable[[dict], bool], timeout_s: float,
                   description: str) -> dict:
        deadline = time.monotonic() + timeout_s
        while True:
            try:
                snapshot = self.snapshot()
                if predicate(snapshot):
                    return snapshot
            except FileBrowserUnavailable:
                snapshot = {}
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f'timed out after {timeout_s}s waiting for: {description}')
            QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 50)
            time.sleep(0.1)


# ── steps ────────────────────────────────────────────────────────────────────

def expect_browser(browser: FileBrowserClient) -> dict:
    """Wait for the browser to come up and answer."""
    try:
        snapshot = browser.wait_until(lambda s: bool(s.get('current_dir')),
                                      timeouts.APP_START, 'the File Browser on the bus')
    except TimeoutError as exc:
        report('File Browser up', 'FAIL',
               'no answer from its test API — is the tile the one that runs the repo '
               'copy, and was KD started with KD_TEST_API=1?')
        raise ScenarioAborted('the File Browser never answered') from exc
    report('File Browser up', 'PASS',
           f'showing {snapshot["current_dir"]} ({snapshot["entries"]} entries)')
    return snapshot


def _prove_the_pad_arrives(browser: FileBrowserClient, pad: VirtualPad) -> None:
    """Press until the cursor demonstrably moves, and only then let the run believe it.

    The browser answers its test API a little before it starts reading the pad, so a
    press that follows the launch too closely is simply lost. Retried rather than slept
    off: a press that moves the cursor is the only thing that tells "not listening yet"
    apart from "not listening at all", and the retry is what makes the difference
    harmless. Without this the walk below could open on a folder, press A into an app
    that is not listening, and blame the app for standing still.
    """
    deadline = time.monotonic() + timeouts.APP_START
    presses = 0
    while time.monotonic() < deadline:
        presses += 1
        before = browser.snapshot()['focused_index']
        pad.right()
        try:
            browser.wait_until(lambda s, b=before: s['focused_index'] != b,
                               timeouts.TILE_FOCUS, f'the cursor to move off entry {before}')
        except TimeoutError:
            continue
        report('the pad reaches the File Browser', 'PASS',
               f'the cursor moved off entry {before} — {presses} press(es)')
        return
    report('the pad reaches the File Browser', 'FAIL',
           f'the cursor never moved: {presses} press(es) over {timeouts.APP_START:.0f}s')
    raise ScenarioAborted('the File Browser is not reading the pad')


def make_folder_to_browse() -> Path:
    folder = Path(tempfile.mkdtemp(prefix=_SORTS_NEAR_THE_TOP, dir=Path.home()))
    for number in range(TEXT_FILES_FILLING_A_FEW_ROWS_WITHOUT_SCROLLING):
        (folder / f'{number:02}.txt').touch()
    _paint_a_picture(folder / PICTURE)
    shutil.copyfile(_SAMPLE_VIDEO, folder / VIDEO)
    return folder


def _paint_a_picture(path: Path) -> None:
    picture = QImage(640, 360, QImage.Format.Format_RGB32)
    picture.fill(QColor('teal'))
    picture.save(str(path))


def remove_folder(folder: Path) -> None:
    shutil.rmtree(folder, ignore_errors=True)


def plant_files_in_user_folders() -> dict[str, Path]:
    planted = {}
    for name in user_folders.IN_SIDEBAR_ORDER:
        folder = user_folders.locate(name)
        if folder is None:
            continue
        handle, path = tempfile.mkstemp(prefix=_SORTS_NEAR_THE_TOP, suffix='.txt', dir=folder)
        os.close(handle)
        planted[name] = Path(path)
    return planted


def remove_planted_files(planted: dict[str, Path]) -> None:
    for path in planted.values():
        path.unlink(missing_ok=True)


def visit_user_folders(browser: FileBrowserClient, pad: VirtualPad,
                       planted: dict[str, Path]) -> None:
    _return_to_the_first_entry(browser, pad)
    _step_onto_the_sidebar(browser, pad)
    for position, name in enumerate(user_folders.IN_SIDEBAR_ORDER, start=1):
        _step_to_the_bookmark(browser, pad, position)
        if name not in planted:
            report(f'the {name} shortcut opens its folder', 'INFO', 'this user has no such folder')
            continue
        _expect_the_folder_and_its_file(browser, name, planted[name])


def _step_onto_the_sidebar(browser: FileBrowserClient, pad: VirtualPad) -> None:
    pad.left()
    try:
        browser.wait_until(lambda s: s['zone'] == 'sidebar', timeouts.TILE_FOCUS,
                           'the cursor on the sidebar')
    except TimeoutError as exc:
        report('the cursor went to the sidebar', 'FAIL',
               f'it is in the {browser.snapshot()["zone"]!r} zone')
        raise ScenarioAborted('the sidebar never took the cursor') from exc


def _step_to_the_bookmark(browser: FileBrowserClient, pad: VirtualPad, position: int) -> None:
    here = browser.snapshot()['bookmark']
    while here != position:
        pad.down() if here < position else pad.up()
        try:
            here = browser.wait_until(lambda s, b=here: s['bookmark'] != b, timeouts.TILE_FOCUS,
                                      f'the cursor to move off shortcut {here}')['bookmark']
        except TimeoutError as exc:
            report('the cursor walks the shortcuts', 'FAIL', f'it would not move off {here}')
            raise ScenarioAborted('the sidebar cursor is stuck') from exc


def _expect_the_folder_and_its_file(browser: FileBrowserClient, name: str, planted: Path) -> None:
    what = f'the {name} shortcut opens its folder'
    try:
        browser.wait_until(lambda s: Path(s['current_dir']) == planted.parent,
                           timeouts.APP_START, f'the browser in {planted.parent}')
    except TimeoutError:
        report(what, 'FAIL', f'it shows {browser.snapshot()["current_dir"]}, not {planted.parent}')
        return
    if browser.shows(planted.name):
        report(what, 'PASS', f'{planted.parent}, with the file put there for the test')
    else:
        report(what, 'FAIL', f'{planted.parent} is open, but {planted.name!r} is not listed')


def browse_folder(browser: FileBrowserClient, pad: VirtualPad, folder: Path) -> None:
    _prove_the_pad_arrives(browser, pad)
    _return_to_the_first_entry(browser, pad)
    _walk_to(browser, pad, folder.name)
    _walk_into(browser, pad, folder)
    _expect_thumbnails_of_the_picture_and_the_video(browser)
    _check_vertical_moves_keep_the_column(browser, pad)
    _walk_back_out(browser, pad, folder)


def _press_and_await_move(browser: FileBrowserClient, press: Callable[[], None]) -> dict:
    before = browser.snapshot()['focused_index']
    press()
    try:
        return browser.wait_until(lambda s: s['focused_index'] != before,
                                  timeouts.TILE_FOCUS, f'the cursor to move off entry {before}')
    except TimeoutError as exc:
        report('the cursor follows the pad', 'FAIL', f'it would not move off entry {before}')
        raise ScenarioAborted('the File Browser stopped reading the pad') from exc


def _return_to_the_first_entry(browser: FileBrowserClient, pad: VirtualPad) -> None:
    while browser.snapshot()['focused_index'] > 0:
        _press_and_await_move(browser, pad.left)


def _walk_to(browser: FileBrowserClient, pad: VirtualPad, entry: str) -> None:
    snapshot = browser.snapshot()
    reachable = min(snapshot['entries'], MAX_ENTRIES_WALKED)
    while snapshot['focused_entry'] != entry and snapshot['focused_index'] < reachable - 1:
        snapshot = _press_and_await_move(browser, pad.right)
    if snapshot['focused_entry'] != entry:
        report('the cursor walked to a folder', 'FAIL',
               f'{entry!r} is not among the first {reachable} entries')
        raise ScenarioAborted('the folder to browse was not found')
    report('the cursor walked to a folder', 'PASS', f'the cursor is on {entry!r}')


def _walk_into(browser: FileBrowserClient, pad: VirtualPad, folder: Path) -> None:
    pad.confirm()
    try:
        browser.wait_until(lambda s: s['current_dir'] == str(folder),
                           timeouts.APP_START, f'the browser inside {folder}')
    except TimeoutError as exc:
        report('walked into a folder', 'FAIL',
               f'A pressed, now in {browser.snapshot()["current_dir"]}')
        raise ScenarioAborted('the File Browser did not open the folder') from exc
    report('walked into a folder', 'PASS', str(folder))


def _expect_thumbnails_of_the_picture_and_the_video(browser: FileBrowserClient) -> None:
    for name in (PICTURE, VIDEO):
        step = f'a thumbnail is made of {name}'
        try:
            browser.wait_until(lambda s, n=name: n in s['thumbnails'], timeouts.THUMBNAIL, step)
        except TimeoutError:
            report(step, 'FAIL', f'thumbnails shown: {browser.snapshot()["thumbnails"]}')
        else:
            report(step, 'PASS', 'the file is new, so it was not waiting in the cache')


def _walk_to_the_second_row(browser: FileBrowserClient, pad: VirtualPad) -> int | None:
    here = browser.snapshot()
    while here['focused_index'] < here['entries'] - 1:
        previous, here = here, _press_and_await_move(browser, pad.right)
        wrapped_to_a_new_row = here['focused_left'] <= previous['focused_left']
        if wrapped_to_a_new_row:
            return here['focused_index']
    return None


def _check_vertical_moves_keep_the_column(browser: FileBrowserClient, pad: VirtualPad) -> None:
    second_row = _walk_to_the_second_row(browser, pad)
    if second_row is None:
        report('up and down keep the column', 'WARN', 'every icon fits in one row')
        return
    back_on_the_first_entry = _press_lands_on(
        browser, pad.up, 0, 'up lands on the icon directly above')
    if back_on_the_first_entry:
        _press_lands_on(
            browser, pad.down, second_row, 'down lands on the icon directly below')


def _press_lands_on(browser: FileBrowserClient, press: Callable[[], None],
                    expected: int, step: str) -> bool:
    before = browser.snapshot()['focused_index']
    press()
    try:
        browser.wait_until(lambda s: s['focused_index'] == expected, timeouts.TILE_FOCUS,
                           f'the cursor on entry {expected}')
    except TimeoutError:
        landed = browser.snapshot()['focused_index']
        report(step, 'FAIL', f'from entry {before} to {landed}, not {expected}')
        return False
    report(step, 'PASS', f'from entry {before} to {expected}')
    return True


def _walk_back_out(browser: FileBrowserClient, pad: VirtualPad, folder: Path) -> None:
    pad.back()
    try:
        browser.wait_until(lambda s: s['current_dir'] == str(folder.parent),
                           timeouts.APP_START, f'the browser back in {folder.parent}')
    except TimeoutError:
        report('walked back out', 'FAIL',
               f'B pressed, still in {browser.snapshot()["current_dir"]}')
        return
    report('walked back out', 'PASS', f'back in {folder.parent}')


def shut_down(browser: FileBrowserClient) -> None:
    """Leave no browser behind. A scenario that gives up half way leaves the app on
    screen, and Kasual Desktop keeps believing in it — the teardown then waits out its
    whole timeout for a foreground that will never clear, and the next run starts under
    somebody else's window."""
    try:
        pid = browser.snapshot().get('pid')
    except FileBrowserUnavailable:
        return
    if not pid or not processes.is_alive(pid):
        return
    print(f'  File Browser (pid {pid}) still up — closing it', flush=True)
    for end in (processes.ask_to_exit, processes.force_to_exit):
        end(pid)
        deadline = time.monotonic() + timeouts.EXIT
        while time.monotonic() < deadline:
            if not processes.is_alive(pid):
                return
            time.sleep(0.2)


def expect_gone(browser: FileBrowserClient) -> None:
    """Closed means the process is *gone*, not merely off screen — its API stops
    answering when it does."""
    deadline = time.monotonic() + timeouts.EXIT
    while time.monotonic() < deadline:
        try:
            browser.snapshot()
        except FileBrowserUnavailable:
            report('File Browser closed', 'PASS', 'its test API no longer answers')
            return
        QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 50)
        time.sleep(0.2)
    report('File Browser closed', 'FAIL', 'it is still answering on the bus')
