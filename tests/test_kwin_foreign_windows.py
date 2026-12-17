"""KWin: whether a listed window is in sight, and the script that minimizes one window."""

from unittest.mock import patch

import pytest

from infrastructure.kde.wm.window_manager import KWinWindowManager, to_window


@pytest.mark.parametrize("reported, in_sight", [
    ({"minimized": False}, True),
    ({"minimized": True}, False),
    ({}, False),
])
def test_only_a_window_reported_unminimized_is_in_sight(reported, in_sight):
    assert to_window({"id": "{u}", "pid": 1, **reported}).in_sight is in_sight


@pytest.mark.parametrize("operation, minimized", [
    ("put_away_window", "true"), ("bring_back_window", "false"),
])
def test_the_script_sets_the_minimized_state_of_that_one_window(operation, minimized):
    wm = KWinWindowManager.__new__(KWinWindowManager)
    with patch.object(KWinWindowManager, "_run_fire_and_forget") as run:
        getattr(wm, operation)("{abc}")
    script = run.call_args.args[0]
    assert "var target = '{abc}';" in script
    assert f"ws[i].minimized = {minimized};" in script
