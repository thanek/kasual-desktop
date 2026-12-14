"""AppsChannel: the pad goes to the attached app in front, and only to it; so do the hints it asks to show."""

import json
import sys
from unittest.mock import MagicMock, patch

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="session bus channel is Linux-only")

from domain.input.gamepad_events import GamepadConnected
from kasual_kit.kasual_bus import (
    APPS_INTERFACE, APPS_PATH, PAD_CHANGED_SIGNAL, PAD_FRAME_SIGNAL, PAD_HOLDER_SIGNAL,
)
from kasual_kit.hints import Button, ButtonHint, Direction, Hints
from kasual_kit.pad_controls import PadButton, PadFamily
from kasual_kit.pad_frame import PadAnalog, PadFrame

APP_PID = 4242
APP_NAME = ":1.77"
HELPER_PID = 5151
STRANGER_PID = 6161
PARENTS = {HELPER_PID: APP_PID, APP_PID: 1, STRANGER_PID: 1}


class FakeClock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


@pytest.fixture
def bus():
    fake = MagicMock()
    fake.registerObject.return_value = True
    fake.registerService.return_value = True
    return fake


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def channel_for(qapp, bus, clock):
    from infrastructure.linux.apps_channel import AppsChannel

    def build(foreground_pid=APP_PID, on_hints_changed=lambda: None, on_keys_used=lambda: None):
        subscribers = []
        pad_listeners = []
        holder_listeners = []
        with patch("infrastructure.linux.apps_channel.QDBusConnection.sessionBus", return_value=bus):
            channel = AppsChannel(
                on_app_frame=lambda handler: subscribers.append(handler),
                on_pad_connected=lambda handler: pad_listeners.append(handler),
                on_pad_holder_changed=lambda handler: holder_listeners.append(handler),
                foreground_pid=lambda: foreground_pid,
                tile_pids=lambda: [APP_PID],
                parent_of=PARENTS.get,
                now=clock,
                on_hints_changed=on_hints_changed,
                on_keys_used=on_keys_used,
            )
        channel._attached[APP_NAME] = APP_PID
        channel.pad_connected = pad_listeners[0]
        channel.pad_holder_changed = holder_listeners[0]
        return channel, subscribers[0]
    return build


def attach(channel, bus, pid, name=":1.99", app_id="kasual-file-browser"):
    message = MagicMock()
    message.service.return_value = name
    bus.interface.return_value.servicePid.return_value.value.return_value = pid
    return json.loads(channel.Attach(app_id, message))


def sent_frames(bus, to=APP_NAME):
    frames = []
    for call in bus.send.call_args_list:
        message = call.args[0]
        if message.service() != to:
            continue
        assert message.path() == APPS_PATH
        assert message.interface() == APPS_INTERFACE
        assert message.member() == PAD_FRAME_SIGNAL
        frames.append(PadFrame.from_json(message.arguments()[0]))
    return frames


def test_publishes_itself(channel_for, bus):
    channel_for()
    bus.registerObject.assert_called_once()
    bus.registerService.assert_called_once()


def test_button_goes_to_the_app_in_front(channel_for, bus):
    _, queue = channel_for()
    queue(PadFrame(pressed=[PadButton.SOUTH]))
    assert sent_frames(bus) == [PadFrame(pressed=[PadButton.SOUTH])]


def test_nothing_goes_out_when_another_app_is_in_front(channel_for, bus):
    _, queue = channel_for(foreground_pid=1)
    queue(PadFrame(pressed=[PadButton.SOUTH]))
    bus.send.assert_not_called()


def test_fast_motion_is_held_back_and_then_sent(channel_for, bus, clock, qapp):
    channel, queue = channel_for()
    queue(PadFrame(analogs={PadAnalog.RIGHT_X: 0.1}))
    clock.t += 0.001
    queue(PadFrame(analogs={PadAnalog.RIGHT_X: 0.9}))
    assert len(sent_frames(bus)) == 1
    assert channel._timer.isActive()
    clock.t += 1.0
    channel._send_due_motion()
    assert sent_frames(bus)[-1] == PadFrame(analogs={PadAnalog.RIGHT_X: 0.9})


def test_attach_answers_the_protocol_version_and_that_the_tile_gets_the_pad(channel_for, bus):
    channel, _ = channel_for()
    assert attach(channel, bus, APP_PID) == {"version": 1, "pad_family": "xbox", "feeds_pad": True}


def test_a_process_kasual_desktop_did_not_start_is_not_fed(channel_for, bus):
    channel, queue = channel_for()
    assert attach(channel, bus, STRANGER_PID, name=":1.98")["feeds_pad"] is False
    queue(PadFrame(pressed=[PadButton.SOUTH]))
    assert sent_frames(bus, to=":1.98") == []


def test_a_helper_the_app_in_front_started_gets_the_pad_too(channel_for, bus):
    channel, queue = channel_for()
    assert attach(channel, bus, HELPER_PID, name=":1.98", app_id="kasual-web")["feeds_pad"] is True
    queue(PadFrame(pressed=[PadButton.SOUTH]))
    assert sent_frames(bus, to=":1.98") == [PadFrame(pressed=[PadButton.SOUTH])]
    assert sent_frames(bus) == [PadFrame(pressed=[PadButton.SOUTH])]


def test_a_new_pad_is_announced_to_every_app(channel_for, bus):
    channel, _ = channel_for()
    channel.pad_connected(GamepadConnected(PadFamily.PLAYSTATION))
    message = bus.send.call_args.args[0]
    assert message.member() == PAD_CHANGED_SIGNAL
    assert message.service() == ""
    assert json.loads(message.arguments()[0]) == {"pad_family": "playstation"}


def test_attach_after_a_pad_names_its_family(channel_for, bus):
    channel, _ = channel_for()
    channel.pad_connected(GamepadConnected(PadFamily.NINTENDO))
    assert attach(channel, bus, APP_PID, app_id="kasual-youtube")["pad_family"] == "nintendo"


def test_kasual_desktop_taking_the_pad_is_announced(channel_for, bus):
    channel, _ = channel_for()
    channel.pad_holder_changed(True)
    message = bus.send.call_args.args[0]
    assert message.member() == PAD_HOLDER_SIGNAL
    assert json.loads(message.arguments()[0]) == {"kasual_desktop_holds_it": True}


BROWSING = Hints(directions=(Direction.UP, Direction.DOWN), overlay=None,
                 actions=(ButtonHint(Button.A, "Otwórz"),))


def from_sender(name=APP_NAME):
    message = MagicMock()
    message.service.return_value = name
    return message


def test_hints_of_the_app_in_front_are_the_ones_shown(channel_for):
    changes = []
    channel, _ = channel_for(on_hints_changed=lambda: changes.append(True))
    channel.ShowHints(BROWSING.to_json(), from_sender())
    assert channel.hints_in_front() == BROWSING
    assert changes == [True]


def test_hints_of_an_app_behind_another_are_not_shown(channel_for):
    channel, _ = channel_for(foreground_pid=1)
    channel.ShowHints(BROWSING.to_json(), from_sender())
    assert channel.hints_in_front() is None


def test_a_helper_of_the_app_in_front_shows_hints_without_attaching(channel_for, bus):
    channel, _ = channel_for()
    bus.interface.return_value.servicePid.return_value.value.return_value = HELPER_PID
    channel.ShowHints(BROWSING.to_json(), from_sender(":1.98"))
    assert channel.hints_in_front() == BROWSING


def test_hidden_hints_are_gone(channel_for):
    channel, _ = channel_for()
    channel.ShowHints(BROWSING.to_json(), from_sender())
    channel.HideHints(from_sender())
    assert channel.hints_in_front() is None


def test_hints_leave_with_the_app_that_sent_them(channel_for):
    changes = []
    channel, _ = channel_for(on_hints_changed=lambda: changes.append(True))
    channel.ShowHints(BROWSING.to_json(), from_sender())
    channel._departures._owner_changed(APP_NAME, APP_NAME, "")
    assert channel.hints_in_front() is None
    assert changes == [True, True]


def test_unreadable_hints_change_nothing(channel_for):
    changes = []
    channel, _ = channel_for(on_hints_changed=lambda: changes.append(True))
    channel.ShowHints("not json", from_sender())
    assert channel.hints_in_front() is None
    assert changes == []


def test_keys_used_in_the_app_in_front_turn_the_hints_to_keys(channel_for):
    uses = []
    channel, _ = channel_for(on_keys_used=lambda: uses.append(True))
    channel.KeysUsed(from_sender())
    assert uses == [True]


def test_keys_used_in_an_app_behind_another_change_nothing(channel_for):
    uses = []
    channel, _ = channel_for(foreground_pid=1, on_keys_used=lambda: uses.append(True))
    channel.KeysUsed(from_sender())
    assert uses == []
