"""Tests for the command-line caller and the Hyprland options set through it."""

import subprocess
import sys
from unittest.mock import patch

import pytest

from infrastructure.linux import cli
from infrastructure.wlroots import hyprctl

LUA = "hl.config({})"


class TestCli:
    def test_output_is_what_a_successful_command_said(self):
        assert cli.output([sys.executable, "-c", "print('hello')"]) == "hello"

    def test_a_failed_command_has_a_reply_but_no_output(self):
        failing = [sys.executable, "-c", "print('sorry'); raise SystemExit(3)"]
        assert cli.output(failing) is None
        assert cli.reply(failing) == "sorry"

    def test_a_missing_command_says_nothing(self):
        missing = ["no-such-command-for-kasual-desktop"]
        assert (cli.run(missing), cli.reply(missing), cli.output(missing)) == (None, "", None)

    def test_a_hanging_command_is_given_up(self):
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired("x", 2.0)):
            assert cli.output(["x"]) is None


class TestHyprctl:
    @pytest.mark.parametrize("replies, accepted, asked", [
        (["ok"], True, [["hyprctl", "eval", LUA]]),
        (["unknown request", "ok"], True,
         [["hyprctl", "eval", LUA], ["hyprctl", "keyword", "cursor:x", "1"]]),
        (["unknown request", "no"], False,
         [["hyprctl", "eval", LUA], ["hyprctl", "keyword", "cursor:x", "1"]]),
    ])
    def test_the_keyword_is_tried_only_where_lua_is_refused(self, replies, accepted, asked):
        with patch.object(cli, "reply", side_effect=replies) as reply:
            assert hyprctl.configure(LUA, "cursor:x", "1") is accepted
        assert [call.args[0] for call in reply.call_args_list] == asked

    @pytest.mark.parametrize("answer, option", [
        ('{"int": 1}', {"int": 1}), (None, {}), ("no such option", {}), ("[]", {}),
    ])
    def test_an_unreadable_option_is_empty(self, answer, option):
        with patch.object(cli, "output", return_value=answer):
            assert hyprctl.option("cursor:x") == option
