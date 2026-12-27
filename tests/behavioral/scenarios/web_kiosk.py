"""Tile → Firefox in kiosk mode on a test page → the pad from Kasual Desktop walks it and types
into its text field on the on-screen keyboard, capitals, symbols and a caret moved by the right
stick included, then across the lines of a long text in a text area, done with RT → Close."""

import sys
import tempfile
from pathlib import Path

from infrastructure.linux.firefox import firefox_is_a_snap, firefox_is_mozillas_own_build
from tests.behavioral.harness import extensions, kiosk_page, shell
from tests.behavioral.harness import requirements as require
from tests.behavioral.harness.kiosk_page import KioskPage
from tests.behavioral.harness.report import report
from tests.behavioral.harness.session import Scenario, Session

CARDS = (shell.RETURN_TO_APP, shell.CLOSE_APP, shell.RETURN_TO_DESKTOP)


def _serve_the_test_page(session: Session) -> KioskPage:
    page = KioskPage()
    session.record('kiosk_page_events', page.events)
    session.add_cleanup(page.stop)
    return page


def _open_the_kiosk_from_its_tile(session: Session) -> None:
    session.add_cleanup(kiosk_page.shut_down_kiosk)
    shell.launch_tile(session.kd, session.pad, kiosk_page.TILE_ID)
    kiosk_page.expect_kiosk_window(session.windows)
    shell.check_kd_ceded(session.kd)
    shell.expect_foreground(session.kd, session.kd.tile_name(kiosk_page.TILE_ID))


def _close_the_kiosk_from_the_home_menu(session: Session, name: str) -> None:
    shell.open_home_menu(session.kd, session.pad)
    shell.expect_menu_offers(session.kd, CARDS, focused=shell.RETURN_TO_APP)
    shell.close_from_open_menu(session.kd, session.pad, about=name)
    kiosk_page.expect_kiosk_gone(session.windows)


def _have_the_extension(session: Session) -> None:
    if sys.platform != 'win32':
        report('Kasual Desktop Pad under test', 'INFO', extensions.firefox_extension_in_use())
        return
    folder = tempfile.TemporaryDirectory(prefix='kasual-pad-', ignore_cleanup_errors=True)
    session.add_cleanup(folder.cleanup)
    kiosk_page.lend_the_repos_extension(Path(folder.name))


def _body(session: Session) -> None:
    name = session.kd.tile_name(kiosk_page.TILE_ID)
    page = _serve_the_test_page(session)
    _open_the_kiosk_from_its_tile(session)

    _have_the_extension(session)
    first_word = kiosk_page.expect_the_extension(page)
    kiosk_page.expect_the_pad_from_kasual_desktop(page, first_word)
    kiosk_page.walk_the_grid(page, session.pad)
    kiosk_page.press_the_focused_tile(page, session.pad)
    kiosk_page.type_into_the_text_field(page, session.pad)
    kiosk_page.close_the_keyboard(page, session.pad)
    kiosk_page.type_across_the_lines_of_a_long_text(page, session.pad)
    kiosk_page.finish_typing_with_rt(page, session.pad)

    _close_the_kiosk_from_the_home_menu(session, name)
    shell.expect_home_view_restored(session.kd)


def _firefox_cannot_load_the_pad_extension() -> str:
    if sys.platform == 'win32':
        return ''
    if firefox_is_a_snap():
        return ('Firefox is a snap — Kasual Desktop does not support its web kiosk with it, '
                'and says so instead of launching the tile')
    if firefox_is_mozillas_own_build():
        return ("Firefox is Mozilla's own build, which loads only signed extensions — Kasual "
                'Desktop does not support its web kiosk with it, and says so instead of '
                'launching the tile')
    return ''


SCENARIO = Scenario(
    name='web_kiosk',
    title='open the web kiosk on a test page, walk it with the pad, type into its text field on '
          'the on-screen keyboard (capitals, symbols, the caret), across the lines of a long text, '
          'and close it',
    body=_body,
    unsupported_when=_firefox_cannot_load_the_pad_extension,
    requires=(
        require.throwaway_config('the kiosk page tile and its Firefox profile live only in the seed'),
        require.window_source(),
        require.firefox(),
        require.kasual_desktop_pad_installed(),
        require.web_kiosk_closed(),
        require.tile(kiosk_page.TILE_ID),
    ),
)
