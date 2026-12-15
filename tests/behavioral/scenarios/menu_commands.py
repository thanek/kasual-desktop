"""The menu commands open and close the Home menu, and the keyboard goes where the menu is.

Which surface hears the keyboard is the compositor's decision, so real keys are pressed
and both ends are read back: Kasual Desktop's menu cursor, and the File Browser's.
"""

from __future__ import annotations

import time
from functools import partial

from tests.behavioral.harness import file_browser, shell, timeouts
from tests.behavioral.harness import requirements as require
from tests.behavioral.harness.file_browser import FileBrowserClient
from tests.behavioral.harness.kd_client import KDClient
from tests.behavioral.harness.report import report
from tests.behavioral.harness.session import Scenario, Session
from tests.behavioral.harness.virtual_keyboard import VirtualKeyboard

TILE_ID = 'files'
ENTRIES_FOR_THE_CURSOR_TO_MOVE_BETWEEN = 2


def _expect_the_keyboard_drives_the_menu(
    kd: KDClient, keyboard: VirtualKeyboard, when: str,
) -> None:
    what = f'the keyboard drives the menu {when}'
    time.sleep(timeouts.KEYBOARD_HANDOVER)
    before = shell.focused_menu_action(kd.snapshot())
    for press in (keyboard.up, keyboard.down):
        press()
        try:
            moved = kd.wait_until(lambda s: shell.focused_menu_action(s) != before,
                                  timeouts.TILE_FOCUS, 'the menu cursor to move')
        except TimeoutError:
            continue
        report(what, 'PASS', f'{before!r} → {shell.focused_menu_action(moved)!r}')
        return
    report(what, 'FAIL', f'the menu cursor stayed on {before!r}')


def _expect_the_app_heard_nothing(browser: FileBrowserClient, index_before: int) -> None:
    index = browser.snapshot()['focused_index']
    report('the app under the menu heard no key', 'PASS' if index == index_before else 'FAIL',
           f'entry {index_before} → {index}')


def _expect_the_keyboard_back_in_the_app(
    browser: FileBrowserClient, keyboard: VirtualKeyboard, when: str,
) -> None:
    what = f'the keyboard is back with the app {when}'
    time.sleep(timeouts.KEYBOARD_HANDOVER)
    before = browser.snapshot()['focused_index']
    keyboard.right() if before == 0 else keyboard.left()
    try:
        moved = browser.wait_until(lambda s: s['focused_index'] != before,
                                   timeouts.TILE_FOCUS, 'the File Browser cursor to move')
    except TimeoutError:
        report(what, 'FAIL', f'the File Browser stayed on entry {before}')
        return
    report(what, 'PASS', f'entry {before} → {moved["focused_index"]}')


def _over_the_home_view(kd: KDClient, keyboard: VirtualKeyboard) -> None:
    shell.ask_for_the_menu('show-menu')
    shell.expect_menu_open(kd, True)
    _expect_the_keyboard_drives_the_menu(kd, keyboard, 'on the Home view')
    shell.ask_for_the_menu('hide-menu')
    shell.expect_menu_open(kd, False)


def _over_an_app(
    kd: KDClient, keyboard: VirtualKeyboard, browser: FileBrowserClient,
    opens: str, closes: str,
) -> None:
    index_before = browser.snapshot()['focused_index']
    shell.ask_for_the_menu(opens)
    shell.expect_menu_open(kd, True)
    _expect_the_keyboard_drives_the_menu(kd, keyboard, f'over an app, after {opens}')
    _expect_the_app_heard_nothing(browser, index_before)
    keyboard.escape() if closes == 'Escape' else shell.ask_for_the_menu(closes)
    shell.expect_menu_open(kd, False)
    shell.check_kd_ceded(kd)
    _expect_the_keyboard_back_in_the_app(browser, keyboard, f'after {closes}')


def _body(session: Session) -> None:
    kd, pad = session.kd, session.pad
    keyboard = VirtualKeyboard()
    session.add_cleanup(keyboard.close)
    session.record('keyboard', keyboard.presses)

    _over_the_home_view(kd, keyboard)

    for _ in range(ENTRIES_FOR_THE_CURSOR_TO_MOVE_BETWEEN):
        folder = file_browser.make_folder_to_browse()
        session.add_cleanup(partial(file_browser.remove_folder, folder))
    name = kd.tile_name(TILE_ID)
    shell.launch_tile(kd, pad, TILE_ID)
    browser = FileBrowserClient()
    session.record('file_browser_snapshots', browser.history)
    session.add_cleanup(lambda: file_browser.shut_down(browser))
    file_browser.expect_browser(browser)
    shell.check_kd_ceded(kd)

    _over_an_app(kd, keyboard, browser, opens='toggle-menu', closes='toggle-menu')
    _over_an_app(kd, keyboard, browser, opens='show-menu', closes='Escape')

    shell.open_home_menu(kd, pad)
    shell.close_from_open_menu(kd, pad, about=name)
    file_browser.expect_gone(browser)


SCENARIO = Scenario(
    name='menu_commands',
    title='the menu commands open the Home menu with the keyboard in it, and give it back',
    body=_body,
    requires=(
        require.tile(TILE_ID),
    ),
)
