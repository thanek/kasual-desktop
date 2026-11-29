"""Kasual Desktop → Big Picture → the pad through Steam's UI → The Witcher 3 → out again."""

from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell, steam_ui, witcher3
from tests.behavioral.harness.game import SteamGame, expect_steam_gone
from tests.behavioral.harness.session import Scenario, Session
from tests.behavioral.harness.steam_ui import CefDebugging, SteamUI

STEAM_TILE = 'steam'


def _enable_cef_debugging_before_kd_starts_steam(session: Session) -> None:
    debugging = CefDebugging()
    session.add_cleanup(debugging.restore)
    debugging.enable()


def _open_big_picture_from_its_tile(session: Session) -> SteamUI:
    shell.launch_tile(session.kd, session.pad, STEAM_TILE)
    steam = SteamUI()
    session.add_cleanup(steam.close)
    steam_ui.expect_big_picture(steam)
    steam_ui.expect_window_focus(steam)
    shell.check_kd_ceded(session.kd)
    return steam


def _play_from_steams_own_ui(session: Session, steam: SteamUI) -> None:
    steam_ui.focus_game(steam, session.pad, witcher3.APPID, witcher3.NAME)
    steam_ui.open_game_page(steam, session.pad, witcher3.NAME)
    steam_ui.press_play(session.pad)


def _ask_the_games_window_to_close(session: Session, game: SteamGame,
                                   window: dict) -> None:
    shell.close_from_open_menu(session.kd, session.pad, about=window['title'])
    game.expect_gone()
    shell.expect_home_view_restored(session.kd)


def _close_the_steam_kd_started(session: Session) -> None:
    shell.restore_tile(session.kd, session.pad, STEAM_TILE)
    shell.open_home_menu(session.kd, session.pad, hold=True)
    shell.close_from_open_menu(session.kd, session.pad,
                               about=session.kd.tile_name(STEAM_TILE))
    expect_steam_gone()
    shell.expect_home_view_restored(session.kd)


def _body(session: Session) -> None:
    _enable_cef_debugging_before_kd_starts_steam(session)
    game = SteamGame(session, witcher3.APPID)

    steam = _open_big_picture_from_its_tile(session)
    _play_from_steams_own_ui(session, steam)
    witcher3.get_past_the_launcher(session, game, shell.note_kd_state)

    window = game.wait_fullscreen()
    game.check_process(window)
    shell.check_kd_ceded(session.kd)
    shell.check_home_menu_over_game(session.kd, session.pad, game)

    _ask_the_games_window_to_close(session, game, window)
    _close_the_steam_kd_started(session)


SCENARIO = Scenario(
    name='steam_w3',
    title='launch The Witcher 3 through Steam\'s own UI, driven by the pad KD re-emits, '
          'past the RED Launcher; recall the Home Menu over it, then close the game and '
          'Steam from the Home Menu',
    body=_body,
    requires=(
        require.window_source(),
        require.command('steam'),
        require.steam_devtools_client(),
        require.not_running(
            'steam',
            'Steam is not running (the run starts it, and only a Steam started '
            'afterwards picks up the debug flag)',
            remedy='quit Steam (steam -shutdown) and run again'),
        require.manual(f'Steam is logged in, and {witcher3.NAME} is installed'),
        require.manual(f'{witcher3.NAME} is among the recent games on Big Picture\'s '
                       'home page — that is the row the run walks'),
        require.tile(STEAM_TILE),
    ),
)
