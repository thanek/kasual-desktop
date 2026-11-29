"""AppsChannel: the pad goes to the attached app in front, and only to it."""

import json
import sys
from unittest.mock import MagicMock, patch

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="session bus channel is Linux-only")

from domain.input.gamepad_events import GamepadConnected
from kasual_kit.kasual_bus import (
    APPS_INTERFACE, APPS_PATH, PAD_CHANGED_SIGNAL, PAD_FRAME_SIGNAL, PAD_HOLDER_SIGNAL,
)
from kasual_kit.pad_controls import PadButton, PadFamily
from kasual_kit.pad_frame import PadAnalog, PadFrame

APP_PID = 4242
APP_NAME = ":1.77"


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

    def build(foreground_pid=APP_PID):
        subscribers = []
        pad_listeners = []
        holder_listeners = []
        with patch("infrastructure.linux.apps_channel.QDBusConnection.sessionBus", return_value=bus):
            channel = AppsChannel(
                on_app_frame=lambda handler: subscribers.append(handler),
                on_pad_connected=lambda handler: pad_listeners.append(handler),
                on_pad_holder_changed=lambda handler: holder_listeners.append(handler),
                foreground_pid=lambda: foreground_pid,
                now=clock,
            )
        channel._attached[APP_PID] = APP_NAME
        channel.pad_connected = pad_listeners[0]
        channel.pad_holder_changed = holder_listeners[0]
        return channel, subscribers[0]
    return build


def sent_frames(bus):
    frames = []
    for call in bus.send.call_args_list:
        message = call.args[0]
        assert message.service() == APP_NAME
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


def test_attach_answers_the_protocol_version(channel_for, bus):
    channel, _ = channel_for()
    message = MagicMock()
    message.service.return_value = ":1.99"
    bus.interface.return_value.servicePid.return_value.value.return_value = 777
    reply = json.loads(channel.Attach("kasual-file-browser", message))
    assert reply == {"version": 1, "pad_family": "xbox"}
    assert channel._attached[777] == ":1.99"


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
    message = MagicMock()
    message.service.return_value = ":1.99"
    bus.interface.return_value.servicePid.return_value.value.return_value = 777
    assert json.loads(channel.Attach("kasual-youtube", message))["pad_family"] == "nintendo"


def test_kasual_desktop_taking_the_pad_is_announced(channel_for, bus):
    channel, _ = channel_for()
    channel.pad_holder_changed(True)
    message = bus.send.call_args.args[0]
    assert message.member() == PAD_HOLDER_SIGNAL
    assert json.loads(message.arguments()[0]) == {"kasual_desktop_holds_it": True}
