from unittest.mock import MagicMock

from domain.display.rescale import RescaleWhenIdle


def _apps(running: bool) -> MagicMock:
    apps = MagicMock()
    apps.is_running.return_value = running
    return apps


def _finished_handler(apps: MagicMock):
    return apps.on_finished.call_args.args[0]


def test_a_stale_scale_relaunches_when_no_app_runs():
    relaunch = MagicMock()
    RescaleWhenIdle(lambda: True, _apps(running=False), relaunch).rescale_if_needed()
    relaunch.relaunch_to_fit_the_screen.assert_called_once()


def test_a_current_scale_needs_no_relaunch():
    relaunch = MagicMock()
    RescaleWhenIdle(lambda: False, _apps(running=False), relaunch).rescale_if_needed()
    relaunch.relaunch_to_fit_the_screen.assert_not_called()


def test_a_running_app_postpones_the_relaunch_until_it_ends():
    relaunch = MagicMock()
    apps = _apps(running=True)
    RescaleWhenIdle(lambda: True, apps, relaunch).rescale_if_needed()
    relaunch.relaunch_to_fit_the_screen.assert_not_called()

    apps.is_running.return_value = False
    _finished_handler(apps)(MagicMock())
    relaunch.relaunch_to_fit_the_screen.assert_called_once()


def test_repeated_screen_changes_announce_one_relaunch():
    relaunch = MagicMock()
    rescale = RescaleWhenIdle(lambda: True, _apps(running=False), relaunch)
    rescale.rescale_if_needed()
    rescale.rescale_if_needed()
    relaunch.relaunch_to_fit_the_screen.assert_called_once()
