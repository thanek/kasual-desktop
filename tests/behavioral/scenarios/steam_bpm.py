"""Kasual Desktop → Steam tile → Big Picture, with nothing of KD over it → the Home Menu
over it → back to Big Picture → Steam closed from the Home Menu."""

import sys

from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell, steam_ui
from tests.behavioral.harness.game import expect_steam_gone, shut_down_steam
from tests.behavioral.harness.session import Scenario, Session
from tests.behavioral.harness.steam_ui import CefDebugging, SteamUI

STEAM_TILE = 'steam'

MENU_OVER_STEAM = (shell.RETURN_TO_APP, shell.CLOSE_APP, shell.RETURN_TO_DESKTOP)


def _enable_cef_debugging_before_kd_starts_steam(session: Session) -> None:
    debugging = CefDebugging()
    session.add_cleanup(debugging.restore)
    debugging.enable()


def _open_big_picture_from_its_tile(session: Session) -> SteamUI:
    session.add_cleanup(shut_down_steam)
    shell.launch_tile(session.kd, session.pad, STEAM_TILE)
    steam = SteamUI()
    session.add_cleanup(steam.close)
    steam_ui.expect_big_picture(steam)
    return steam


def _expect_big_picture_in_front(session: Session, steam: SteamUI) -> None:
    steam_ui.expect_window_focus(steam, session)
    shell.check_kd_ceded(session.kd)
    shell.expect_foreground(session.kd, session.kd.tile_name(STEAM_TILE))
    steam_ui.expect_pad_moves_the_focus(steam, session)


def _open_the_home_menu_over_steam(session: Session) -> None:
    shell.open_home_menu(session.kd, session.pad, hold=True)
    shell.expect_menu_offers(session.kd, MENU_OVER_STEAM, focused=shell.RETURN_TO_APP)


def _return_to_steam(session: Session, steam: SteamUI) -> None:
    _open_the_home_menu_over_steam(session)
    shell.pick_menu_action(session.kd, session.pad, shell.RETURN_TO_APP)
    _expect_big_picture_in_front(session, steam)


def _back_out_with_a_slow_press(session: Session, steam: SteamUI) -> None:
    _open_the_home_menu_over_steam(session)
    session.pad.back(hold_s=0.4)
    steam_ui.expect_window_focus(steam, session)
    steam_ui.expect_no_menu_of_its_own(steam, 'B closed the Home Menu')


def _close_steam(session: Session) -> None:
    _open_the_home_menu_over_steam(session)
    shell.close_from_open_menu(session.kd, session.pad,
                               about=session.kd.tile_name(STEAM_TILE))
    expect_steam_gone()
    shell.expect_home_view_restored(session.kd)


def _body(session: Session) -> None:
    _enable_cef_debugging_before_kd_starts_steam(session)
    steam = _open_big_picture_from_its_tile(session)
    _expect_big_picture_in_front(session, steam)
    _return_to_steam(session, steam)
    if sys.platform == 'win32':
        steam_ui.expect_no_menu_of_its_own(steam, 'the first Home hold')
        _back_out_with_a_slow_press(session, steam)
    _close_steam(session)


SCENARIO = Scenario(
    name='steam_bpm',
    title='open Big Picture from the Steam tile with nothing of KD over it, recall the '
          'Home Menu over it and return, then close Steam from the Home Menu',
    body=_body,
    requires=(
        require.window_source(),
        require.steam_client(),
        require.steam_devtools_client(),
        require.steam_dir_writable(),
        require.not_running(
            'steam',
            'Steam is not running (the run starts it, and only a Steam started '
            'afterwards picks up the debug flag)',
            remedy='quit Steam (steam -shutdown) and run again'),
        require.manual('Steam is logged in'),
        require.tile(STEAM_TILE),
    ),
)
