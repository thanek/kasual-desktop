"""An app's hints go to Kasual Desktop, translated, and only when they change."""

import json
import sys
from unittest.mock import MagicMock, patch

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="session bus is Linux-only")

from kasual_kit.hints import Button, ButtonHint, Direction, Hints
from kasual_kit.kasual_bus import APPS_INTERFACE, HIDE_HINTS_METHOD, KEYS_USED_METHOD, SHOW_HINTS_METHOD

BROWSING = Hints(directions=(Direction.UP,), overlay=ButtonHint(Button.HOME, "Menu"),
                 actions=(ButtonHint(Button.A, "Open"),))


@pytest.fixture
def sent(qapp):
    from kasual_kit.kd_hint_bar import KasualDesktopHintBar
    bus = MagicMock()
    with patch("kasual_kit.kd_hint_bar.QDBusConnection.sessionBus", return_value=bus), \
         patch("kasual_kit.kd_hint_bar.QDBusServiceWatcher"):
        bar = KasualDesktopHintBar(translate=lambda label: label.upper())

    def calls():
        return [(message.member(), [json.loads(a) for a in message.arguments()])
                for message in (call.args[0] for call in bus.send.call_args_list)
                if message.interface() == APPS_INTERFACE]
    return bar, calls


def test_hints_go_out_translated(sent):
    bar, calls = sent
    bar.show_hints(BROWSING)
    member, [hints] = calls()[-1]
    assert member == SHOW_HINTS_METHOD
    assert Hints.from_json(json.dumps(hints)).actions == (ButtonHint(Button.A, "OPEN"),)
    assert hints["nav_label"] == "NAVIGATE"


def test_the_same_hints_go_out_once(sent):
    bar, calls = sent
    bar.show_hints(BROWSING)
    bar.show_hints(BROWSING)
    assert len(calls()) == 1


def test_hiding_the_bar_takes_the_hints_back_and_showing_restores_them(sent):
    bar, calls = sent
    bar.show_hints(BROWSING)
    bar.setVisible(False)
    assert calls()[-1] == (HIDE_HINTS_METHOD, [])
    bar.setVisible(True)
    assert calls()[-1][0] == SHOW_HINTS_METHOD


def test_a_returning_kasual_desktop_gets_the_hints_again(sent):
    bar, calls = sent
    bar.show_hints(BROWSING)
    bar._resend("org.consoledesktop.KasualDesktop")
    assert [member for member, _ in calls()] == [SHOW_HINTS_METHOD, SHOW_HINTS_METHOD]


def test_keys_used_in_the_app_are_told_every_time(sent):
    bar, calls = sent
    bar.keys_used()
    bar.keys_used()
    assert calls() == [(KEYS_USED_METHOD, []), (KEYS_USED_METHOD, [])]
