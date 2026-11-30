"""Kasual Desktop → The Witcher 3 tile → a cold Steam → the game → the Home Menu."""

from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell, steam_ui, timeouts, witcher3
from tests.behavioral.harness.game import SteamGame
from tests.behavioral.harness.session import Scenario, Session
from tests.behavioral.harness.steam_ui import CefDebugging, SteamUI


def _enable_cef_debugging_before_the_tile_starts_steam(session: Session) -> None:
    debugging = CefDebugging()
    session.add_cleanup(debugging.restore)
    debugging.enable()


def _push_the_dropped_launch_through_big_picture(session: Session) -> None:
    steam = SteamUI()
    session.add_cleanup(steam.close)
    steam_ui.expect_big_picture(steam)
    steam_ui.expect_window_focus(steam)
    steam_ui.focus_game(steam, session.pad, witcher3.APPID, witcher3.NAME)
    steam_ui.open_game_page(steam, session.pad, witcher3.NAME)
    steam_ui.press_play(session.pad)


def _body(session: Session) -> None:
    _enable_cef_debugging_before_the_tile_starts_steam(session)
    game = SteamGame(session, witcher3.APPID)
    shell.launch_tile(session.kd, session.pad, witcher3.TILE_ID)

    cold_start_dropped_the_launch = not game.launched(timeouts.GAME_LAUNCH)
    if cold_start_dropped_the_launch:
        game.expect_launch_dropped()
        _push_the_dropped_launch_through_big_picture(session)
    witcher3.get_past_the_launcher(session, game, shell.check_kd_below)

    window = game.wait_fullscreen()
    game.check_process(window)
    shell.check_kd_ceded(session.kd)
    shell.check_home_menu_over_game(session.kd, session.pad, game)


SCENARIO = Scenario(
    name='w3_cold',
    title='launch The Witcher 3 from its tile with Steam cold, pushing it through Big '
          'Picture if the cold start drops the launch, past the RED Launcher',
    body=_body,
    requires=(
        require.window_source(),
        require.command('steam'),
        require.steam_devtools_client(),
        require.steam_dir_writable(),
        require.not_running(
            'steam',
            'Steam is not running (a cold start is the whole point, and only a Steam '
            'started afterwards picks up the debug flag)',
            remedy='quit Steam (steam -shutdown) and run again'),
        require.manual(f'Steam is logged in, and {witcher3.NAME} is installed'),
        require.manual(f'{witcher3.NAME} is among the recent games on Big Picture\'s '
                       'home page — the row the push walks'),
        require.tile(witcher3.TILE_ID),
    ),
)
