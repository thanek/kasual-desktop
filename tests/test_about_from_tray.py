"""The About box opened from the tray menu."""

from unittest.mock import MagicMock, patch

import session


def _about_opener(mock_gamepad, opened):
    with patch.object(session, "SystemTray") as tray:
        session.build_tray(
            feedback=MagicMock(), desktop=MagicMock(), log_viewer=MagicMock(), version="1.0",
            gamepad=mock_gamepad, displays=MagicMock(), quit_fn=MagicMock(), keep_alive=opened.append)
    return tray.call_args.kwargs["on_about"]


def test_only_one_is_open_at_a_time(mock_gamepad):
    opened = []
    open_about = _about_opener(mock_gamepad, opened)
    open_about()
    open_about()
    assert len(opened) == 1


def test_it_opens_again_once_closed(mock_gamepad):
    opened = []
    open_about = _about_opener(mock_gamepad, opened)
    open_about()
    mock_gamepad.inject("cancel")
    open_about()
    assert len(opened) == 2
