"""Tests for restarting on Windows: the old process ends and a new one follows it."""

import sys
from unittest.mock import MagicMock, patch

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows restart")

from infrastructure.windows import session_restart  # noqa: E402
from infrastructure.windows.session_restart import SuccessorSessionRestart  # noqa: E402


def test_covers_the_screen_before_quitting_and_only_once():
    calls = []
    app = MagicMock()
    app.quit.side_effect = lambda: calls.append("quit")
    restart = SuccessorSessionRestart(app, lambda: calls.append("cover"))
    restart.restart()
    restart.restart()
    assert calls == ["cover", "quit"]


def test_starts_no_successor_unless_asked():
    with patch.object(session_restart.subprocess, "Popen") as popen:
        SuccessorSessionRestart(MagicMock()).hand_over_if_requested()
    popen.assert_not_called()


def test_the_successor_runs_the_same_command(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["windows_main.py", "--flag"])
    restart = SuccessorSessionRestart(MagicMock())
    restart.restart()
    with patch.object(session_restart.subprocess, "Popen") as popen, pytest.raises(SystemExit) as end:
        restart.hand_over_if_requested()
    assert popen.call_args.args[0] == [sys.executable, "windows_main.py", "--flag"]
    assert end.value.code == 0
