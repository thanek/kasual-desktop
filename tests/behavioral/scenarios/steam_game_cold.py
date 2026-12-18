from tests.behavioral.harness import requirements as require
from tests.behavioral.harness import shell, steam_games, steam_ui, timeouts
from tests.behavioral.harness.session import Scenario, Session
from tests.behavioral.harness.steam_ui import CefDebugging, SteamUI

GAME = steam_games.chosen()


def _enable_cef_debugging_before_the_tile_starts_steam(session: Session) -> None:
    debugging = CefDebugging()
    session.add_cleanup(debugging.restore)
    debugging.enable()


def _push_the_dropped_launch_through_big_picture(session: Session) -> None:
    steam = SteamUI()
    session.add_cleanup(steam.close)
    steam_ui.expect_big_picture(steam)
    steam_ui.expect_window_focus(steam, session.kd)
    steam_ui.focus_game(steam, session.pad, GAME.appid, GAME.name)
    steam_ui.open_game_page(steam, session.pad, GAME.name)
    steam_ui.press_play(session.pad)


def _body(session: Session) -> None:
    _enable_cef_debugging_before_the_tile_starts_steam(session)
    game = GAME.claim(session)
    shell.launch_tile(session.kd, session.pad, GAME.tile_id)

    cold_start_dropped_the_launch = not game.launched(timeouts.GAME_LAUNCH)
    if cold_start_dropped_the_launch:
        game.expect_launch_dropped()
        _push_the_dropped_launch_through_big_picture(session)

    window = game.wait_fullscreen()
    game.check_process(window)
    shell.check_kd_ceded(session.kd)
    shell.check_home_menu_over_game(session.kd, session.pad, game)


SCENARIO = Scenario(
    name='steam_game_cold',
    title=f'launch {GAME.name} from its tile with Steam cold, pushing it through Big '
          'Picture if the cold start drops the launch',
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
        GAME.installed(),
        GAME.among_recent_games_on_big_picture(),
        *GAME.needs,
        require.tile(GAME.tile_id),
    ),
)
