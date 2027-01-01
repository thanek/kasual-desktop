"""
Unit tests for GamepadWatcher (Linux evdev implementation).

Tests:
  - delegation to the handler stack (its own tests: test_input_focus.py)
  - inject
  - _translate (EV_KEY and EV_ABS events, per real pad layout)
  - grabbable_layout and the preference between pads

The _loop thread is always blocked by the mock_gamepad fixture,
so no evdev or UInput hardware is needed. Skipped on Windows —
Windows uses WindowsGamepadWatcher (pygame) with its own tests.
"""

import sys
import types
from unittest.mock import MagicMock, call

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "linux",
    reason="Tests the Linux evdev GamepadWatcher; Windows uses WindowsGamepadWatcher (pygame)",
)

from evdev import ecodes

from domain.input.recall_buttons import RecallButton
from domain.input.vocabulary import OwnTrigger, Trigger
from kasual_kit.navigation import Event
from kasual_kit.pad_controls import PadButton, PadFamily
from kasual_kit.pad_frame import PadAnalog
from real_pads import (
    DUALSHOCK_3, DUALSHOCK_4, GENERIC_USB_PAD, PRO_CONTROLLER, XBOX_OVER_BLUETOOTH,
    XPAD_8BITDO_ULTIMATE,
)


# ── Helpers ────────────────────────────────────────────────────────────────────

def ev(ev_type, code, value):
    """Szybki konstruktor zdarzenia evdev (duck-typing)."""
    return types.SimpleNamespace(type=ev_type, code=code, value=value)


# ── Stos handlerów ─────────────────────────────────────────────────────────────
# Pełna charakteryzacja stosu żyje w test_input_focus.py (InputFocusStack).
# Tu sprawdzamy tylko, że publiczne API watchera deleguje do stosu.

class TestPadHolder:
    def test_kasual_desktop_taking_and_giving_back_the_pad_is_announced(self, mock_gamepad):
        changes = []
        mock_gamepad.on_pad_holder_changed(changes.append)
        menu = lambda e: None
        overlay = lambda e: None
        mock_gamepad.push_handler(menu)
        mock_gamepad.push_handler(overlay)
        mock_gamepad.pop_handler(overlay)
        mock_gamepad.pop_handler(menu)
        assert changes == [True, False]


class TestHandlerStack:
    def test_suppresses_while_a_handler_is_held(self, mock_gamepad):
        h = lambda e: None
        mock_gamepad.push_handler(h)
        assert mock_gamepad._stack.suppressed is True
        mock_gamepad.pop_handler(h)
        assert mock_gamepad._stack.suppressed is False

    def test_top_handler_reflects_stack(self, mock_gamepad):
        h1 = lambda e: None
        h2 = lambda e: None
        mock_gamepad.push_handler(h1)
        mock_gamepad.push_handler(h2)
        assert mock_gamepad.top_handler() is h2


# ── _dispatch ─────────────────────────────────────────────────────────────────

class TestDispatch:
    def test_inject_routes_to_dispatch(self, mock_gamepad):
        received = []
        mock_gamepad.push_handler(lambda e: received.append(e))
        mock_gamepad.inject("cancel")
        assert received == ["cancel"]


# ── _translate: zdarzenia evdev prawdziwych padów ─────────────────────────────

def _on_pad(watcher, capabilities, driver):
    from infrastructure.linux.input.pad_layout import pad_layout
    watcher._layout = pad_layout(capabilities, driver)
    return watcher


def _events_after(watcher, *events):
    received = []
    watcher.push_handler(lambda e: received.append(e))
    for event in events:
        watcher._translate(event)
    watcher._finish_frame()
    return received


def _take(watcher, *events):
    virtual_pad = MagicMock()
    for event in events:
        watcher._take(event, virtual_pad)
    return virtual_pad


def key(code, value=1):
    return ev(ecodes.EV_KEY, code, value)


def axis(code, value):
    return ev(ecodes.EV_ABS, code, value)


@pytest.fixture
def ds4(mock_gamepad):
    return _on_pad(mock_gamepad, DUALSHOCK_4, "playstation")


@pytest.fixture
def xpad(mock_gamepad):
    return _on_pad(mock_gamepad, XPAD_8BITDO_ULTIMATE, "xpad")


@pytest.fixture
def pro_controller(mock_gamepad):
    return _on_pad(mock_gamepad, PRO_CONTROLLER, "nintendo")


@pytest.fixture
def generic(mock_gamepad):
    return _on_pad(mock_gamepad, GENERIC_USB_PAD, "pantherlord")


@pytest.fixture
def ds3(mock_gamepad):
    return _on_pad(mock_gamepad, DUALSHOCK_3, "sony")


@pytest.fixture
def bluetooth_xbox(mock_gamepad):
    return _on_pad(mock_gamepad, XBOX_OVER_BLUETOOTH, "microsoft")


class TestKeyboardShortcuts:
    def test_trigger_btn_mode_skips_the_recall_logic(self, mock_gamepad):
        fired = []
        mock_gamepad.on_btn_mode(lambda: fired.append(True))
        mock_gamepad.trigger_btn_mode()
        assert fired == [True]

    def test_trigger_home_does_the_same(self, mock_gamepad):
        fired = []
        mock_gamepad.on_btn_mode(lambda: fired.append(True))
        mock_gamepad.trigger_home()
        assert fired == [True]


class TestButtons:
    @pytest.mark.parametrize("code, event", [
        (ecodes.BTN_SOUTH, "select"),
        (ecodes.BTN_EAST, "cancel"),
        (ecodes.BTN_NORTH, "actions"),
        (ecodes.BTN_TL, "section_prev"),
        (ecodes.BTN_TR, "section_next"),
    ])
    def test_ds4(self, ds4, code, event):
        assert _events_after(ds4, key(code)) == [event]

    def test_release_emits_nothing(self, ds4):
        assert _events_after(ds4, key(ecodes.BTN_SOUTH, 0)) == []

    def test_unmapped_key_emits_nothing(self, ds4):
        assert _events_after(ds4, key(ecodes.BTN_THUMBL)) == []

    def test_select_then_start_recalls_home(self, ds4):
        fired = []
        ds4.on_btn_mode(lambda: fired.append(True))
        ds4.set_app_btn_mode_trigger(Trigger.SELECT_START_PRESS)
        ds4.push_handler(lambda _event: None)
        _take(ds4, key(ecodes.BTN_SELECT), key(ecodes.BTN_START))
        assert fired == [True]

    def test_xpad_top_button_opens_actions(self, xpad):
        assert _events_after(xpad, key(ecodes.BTN_Y)) == ["actions"]

    def test_left_face_button_is_free(self, ds4):
        assert _events_after(ds4, key(ecodes.BTN_WEST)) == []

    def test_xpad_left_button_is_free(self, xpad):
        assert _events_after(xpad, key(ecodes.BTN_X)) == []

    @pytest.mark.parametrize("code, event", [
        (ecodes.BTN_THUMB2, "select"),
        (ecodes.BTN_THUMB, "cancel"),
        (ecodes.BTN_JOYSTICK, "actions"),
        (ecodes.BTN_BASE, "section_prev"),
        (ecodes.BTN_BASE2, "section_next"),
        (ecodes.BTN_TOP2, "volume_down"),
        (ecodes.BTN_PINKIE, "volume_up"),
    ])
    def test_generic(self, generic, code, event):
        assert _events_after(generic, key(code)) == [event]

    def test_generic_select_then_start_recalls_home(self, generic):
        fired = []
        generic.on_btn_mode(lambda: fired.append(True))
        generic.set_app_btn_mode_trigger(Trigger.SELECT_START_PRESS)
        generic.push_handler(lambda _event: None)
        _take(generic, key(ecodes.BTN_BASE3), key(ecodes.BTN_BASE4))
        assert fired == [True]

    def test_pro_controller_digital_triggers_change_the_volume(self, pro_controller):
        assert _events_after(pro_controller, key(ecodes.BTN_TL2)) == ["volume_down"]
        assert _events_after(pro_controller, key(ecodes.BTN_TR2)) == ["volume_up"]

    def test_ds4_digital_triggers_do_not_double_the_analog_ones(self, ds4):
        assert _events_after(ds4, key(ecodes.BTN_TR2)) == []


class TestDirections:
    @pytest.mark.parametrize("code, value, direction", [
        (ecodes.ABS_HAT0Y, -1, "up"),
        (ecodes.ABS_HAT0Y, 1, "down"),
        (ecodes.ABS_HAT0X, -1, "left"),
        (ecodes.ABS_HAT0X, 1, "right"),
    ])
    def test_hat(self, ds4, code, value, direction):
        assert _events_after(ds4, axis(code, value)) == [direction]

    @pytest.mark.parametrize("code, direction", [
        (ecodes.BTN_DPAD_UP, "up"),
        (ecodes.BTN_DPAD_DOWN, "down"),
        (ecodes.BTN_DPAD_LEFT, "left"),
        (ecodes.BTN_DPAD_RIGHT, "right"),
    ])
    def test_dpad_made_of_buttons(self, ds3, code, direction):
        assert _events_after(ds3, key(code)) == [direction]

    def test_released_dpad_button_lets_it_move_again(self, ds3):
        events = _events_after(ds3, key(ecodes.BTN_DPAD_RIGHT))
        events += _events_after(ds3, key(ecodes.BTN_DPAD_RIGHT, 0))
        events += _events_after(ds3, key(ecodes.BTN_DPAD_RIGHT))
        assert events == ["right", "right"]

    @pytest.mark.parametrize("value, direction", [(0, "left"), (255, "right")])
    def test_ds4_byte_stick(self, ds4, value, direction):
        assert _events_after(ds4, axis(ecodes.ABS_X, value)) == [direction]

    def test_ds4_stick_at_rest_emits_nothing(self, ds4):
        assert _events_after(ds4, axis(ecodes.ABS_X, 130)) == []

    @pytest.mark.parametrize("value, direction", [(-32768, "up"), (32767, "down")])
    def test_xbox_stick(self, xpad, value, direction):
        assert _events_after(xpad, axis(ecodes.ABS_Y, value)) == [direction]

    @pytest.mark.parametrize("code, value, direction", [
        (ecodes.ABS_X, 0, "left"),
        (ecodes.ABS_X, 255, "right"),
        (ecodes.ABS_Y, 0, "up"),
        (ecodes.ABS_Y, 255, "down"),
    ])
    def test_generic_digital_mode_dpad_on_the_stick_axes(self, generic, code, value, direction):
        assert _events_after(generic, axis(code, value)) == [direction]

    def test_generic_digital_mode_dpad_release_lets_it_move_again(self, generic):
        events = _events_after(generic, axis(ecodes.ABS_X, 255))
        events += _events_after(generic, axis(ecodes.ABS_X, 127))
        events += _events_after(generic, axis(ecodes.ABS_X, 255))
        assert events == ["right", "right"]

    def test_right_stick_is_ignored(self, xpad):
        assert _events_after(xpad, axis(ecodes.ABS_RX, 32767)) == []


class TestTriggers:
    def test_ds4_left_trigger_turns_the_volume_down(self, ds4):
        assert _events_after(ds4, axis(ecodes.ABS_Z, 200)) == ["volume_down"]

    def test_ds4_right_trigger_turns_the_volume_up(self, ds4):
        assert _events_after(ds4, axis(ecodes.ABS_RZ, 200)) == ["volume_up"]

    def test_xbox_triggers_over_bluetooth_change_the_volume(self, bluetooth_xbox):
        assert _events_after(bluetooth_xbox, axis(ecodes.ABS_BRAKE, 1000)) == ["volume_down"]
        assert _events_after(bluetooth_xbox, axis(ecodes.ABS_GAS, 1000)) == ["volume_up"]

    def test_light_pull_does_nothing(self, ds4):
        assert _events_after(ds4, axis(ecodes.ABS_Z, 100)) == []

    def test_generic_right_stick_scrolls_rather_than_changing_the_volume(self, generic):
        assert _events_after(generic, axis(ecodes.ABS_RZ, 255)) == [Event.SCROLL_DOWN]


# ── Ramki dla aplikacji na pierwszym planie ───────────────────────────────────

def _frames_for_the_app(watcher, *events):
    frames = []
    watcher.on_app_frame(frames.append)
    for event in events:
        watcher._translate(event)
    watcher._finish_frame()
    return frames


class TestAppFrames:
    def test_app_in_front_gets_the_frame(self, xpad):
        frames = _frames_for_the_app(xpad, key(ecodes.BTN_Y), axis(ecodes.ABS_RX, 32767))
        assert frames[0].pressed == [PadButton.NORTH]
        assert frames[0].analogs[PadAnalog.RIGHT_X] == pytest.approx(1.0)

    def test_kasual_desktop_in_front_keeps_the_frame(self, xpad):
        xpad.push_handler(lambda e: None)
        assert _frames_for_the_app(xpad, key(ecodes.BTN_SOUTH)) == []

    def test_left_face_button_reaches_the_app(self, ds4):
        frames = _frames_for_the_app(ds4, key(ecodes.BTN_WEST))
        assert frames[0].pressed == [PadButton.WEST]

    def test_generic_right_stick_arrives_as_right_stick(self, generic):
        frames = _frames_for_the_app(generic, axis(ecodes.ABS_Z, 255))
        assert frames[0].analogs[PadAnalog.RIGHT_X] == pytest.approx(1.0)

    def test_empty_frame_is_not_sent(self, ds4):
        assert _frames_for_the_app(ds4, key(ecodes.BTN_C)) == []


# ── Wybór urządzenia do przejęcia ─────────────────────────────────────────────

def _device(capabilities, name="pad", path="/dev/input/event99"):
    device = MagicMock()
    device.name = name
    device.path = path
    device.capabilities.return_value = capabilities
    return device


class TestGrabbableLayout:
    def test_real_pad_is_grabbable(self):
        from infrastructure.linux.input.gamepad_watcher import grabbable_layout
        assert grabbable_layout(_device(DUALSHOCK_4)) is not None

    def test_generic_pad_is_grabbable(self):
        from infrastructure.linux.input.gamepad_watcher import grabbable_layout
        assert grabbable_layout(_device(GENERIC_USB_PAD)) is not None

    def test_our_own_virtual_pad_is_not(self):
        from infrastructure.linux.input.gamepad_watcher import VIRTUAL_DEVICE_NAME, grabbable_layout
        assert grabbable_layout(_device(DUALSHOCK_4, name=VIRTUAL_DEVICE_NAME)) is None

    def test_steam_virtual_gamepad_is_not(self):
        from infrastructure.linux.input.gamepad_watcher import grabbable_layout
        steam_pad = _device(XPAD_8BITDO_ULTIMATE, name="Microsoft X-Box 360 pad 0")
        steam_pad.info.vendor, steam_pad.info.product = 0x28DE, 0x11FF
        assert grabbable_layout(steam_pad) is None

    def test_real_gamepad_is_preferred_over_a_generic_one(self, mock_gamepad):
        from unittest.mock import patch
        devices = {"/dev/input/event1": _device(GENERIC_USB_PAD, "generic", "/dev/input/event1"),
                   "/dev/input/event2": _device(DUALSHOCK_4, "ds4", "/dev/input/event2")}
        with patch("infrastructure.linux.input.gamepad_watcher.list_devices",
                   return_value=list(devices)), \
             patch("infrastructure.linux.input.gamepad_watcher.InputDevice",
                   side_effect=devices.get):
            pads = mock_gamepad._pads_by_preference()
        assert [device.name for device, _ in pads] == ["ds4", "generic"]


class TestPadThatDisconnects:
    OWN_PATH = "/dev/input/event50"

    @pytest.fixture
    def now(self, monkeypatch):
        from infrastructure.linux.input import gamepad_watcher
        now = types.SimpleNamespace(seconds=1000.0)
        monkeypatch.setattr(gamepad_watcher.time, "monotonic", lambda: now.seconds)
        return now

    @pytest.fixture
    def connected_devices(self, monkeypatch, now):
        from infrastructure.linux.input import gamepad_watcher
        devices = {}

        def nothing_happens(_read, _write, _error, timeout):
            now.seconds += timeout
            return [], [], []

        monkeypatch.setattr(gamepad_watcher, "list_devices", lambda: list(devices))
        monkeypatch.setattr(gamepad_watcher, "InputDevice", devices.__getitem__)
        monkeypatch.setattr(gamepad_watcher.select, "select", nothing_happens)
        monkeypatch.setattr(gamepad_watcher.time, "sleep", lambda s: nothing_happens([], [], [], s))
        return devices

    @pytest.fixture
    def virtual_pads(self, monkeypatch):
        from infrastructure.linux.input import gamepad_watcher
        created = []

        def mirroring(device, _layout):
            pad = MagicMock(path=self.OWN_PATH)
            pad.let_go.return_value = []
            pad.mirrors.side_effect = lambda other: other.name == device.name
            created.append(pad)
            return pad

        monkeypatch.setattr(gamepad_watcher.VirtualPad, "mirroring", mirroring)
        return created

    @pytest.fixture
    def announced(self, mock_gamepad):
        announced = []
        mock_gamepad.on_connected(lambda _event: announced.append("connected"))
        mock_gamepad.on_disconnected(lambda _event: announced.append("disconnected"))
        return announced

    @pytest.fixture
    def playing(self, mock_gamepad, connected_devices, virtual_pads, announced):
        connected_devices["/dev/input/event1"] = _device(DUALSHOCK_4, "ds4", "/dev/input/event1")
        mock_gamepad._step()
        assert announced == ["connected"]
        return mock_gamepad

    @staticmethod
    def _unplug(watcher, connected_devices):
        device = connected_devices.pop("/dev/input/event1")
        device.read.side_effect = OSError(19, "No such device")
        watcher._lose_the_pad()

    @staticmethod
    def _plug(connected_devices, name="ds4", path="/dev/input/event7"):
        connected_devices[path] = _device(DUALSHOCK_4, name, path)
        return connected_devices[path]

    def test_returned_pad_is_plugged_into_the_same_virtual_one(
            self, playing, connected_devices, virtual_pads, announced):
        self._unplug(playing, connected_devices)
        playing._step()
        returned = self._plug(connected_devices)
        playing._step()
        virtual_pads[0].unplug.assert_called_once()
        virtual_pads[0].plug_into.assert_called_once_with(returned)
        assert len(virtual_pads) == 1
        assert announced == ["connected"]

    def test_own_virtual_pad_is_never_opened_while_waiting(self, playing, connected_devices, virtual_pads):
        self._unplug(playing, connected_devices)
        connected_devices[self.OWN_PATH] = None
        playing._step()
        virtual_pads[0].answer_unannounced_rumble.assert_called()

    def test_pad_that_stays_away_is_announced_and_its_virtual_one_closed(
            self, playing, connected_devices, virtual_pads, announced, now):
        self._unplug(playing, connected_devices)
        now.seconds += 31
        playing._step()
        virtual_pads[0].close.assert_called_once()
        assert announced == ["connected", "disconnected"]

    def test_another_pad_gets_a_virtual_one_of_its_own(self, playing, connected_devices, virtual_pads, announced):
        self._unplug(playing, connected_devices)
        self._plug(connected_devices, name="another")
        playing._step()
        virtual_pads[0].close.assert_called_once()
        assert len(virtual_pads) == 2
        assert announced == ["connected", "disconnected", "connected"]

    def test_awaited_pad_is_preferred_over_another(self, playing, connected_devices, virtual_pads):
        self._unplug(playing, connected_devices)
        self._plug(connected_devices, name="another", path="/dev/input/event6")
        returned = self._plug(connected_devices)
        playing._step()
        virtual_pads[0].plug_into.assert_called_once_with(returned)

    def test_loss_over_kasual_desktop_is_announced_at_once(
            self, playing, connected_devices, virtual_pads, announced):
        playing.push_handler(lambda _event: None)
        self._unplug(playing, connected_devices)
        assert announced == ["connected", "disconnected"]
        self._plug(connected_devices)
        playing._step()
        assert len(virtual_pads) == 1
        assert announced == ["connected", "disconnected", "connected"]

    def test_bundled_app_sees_the_held_controls_let_go(self, playing, connected_devices, virtual_pads):
        frames = []
        playing.on_app_frame(frames.append)
        virtual_pads[0].let_go.return_value = [key(ecodes.BTN_SOUTH, 0), axis(ecodes.ABS_X, 128)]
        self._unplug(playing, connected_devices)
        assert [frame.released for frame in frames] == [[PadButton.SOUTH]]
        assert frames[0].analogs[PadAnalog.LEFT_X] == pytest.approx(0, abs=0.01)

    def test_refresh_still_starts_over(self, playing, connected_devices, virtual_pads, announced):
        playing.refresh()
        playing._step()
        playing._step()
        virtual_pads[0].close.assert_called_once()
        assert len(virtual_pads) == 2
        assert announced == ["connected"]


# ── Skróty przywołujące Home Menu ─────────────────────────────────────────────────

class TestRecallShortcuts:
    @pytest.fixture
    def recalls(self, ds4):
        fired = []
        ds4.on_btn_mode(lambda: fired.append(True))
        yield fired
        ds4._forget_the_pad_state()

    def _frames(self, watcher):
        frames = []
        watcher.on_app_frame(frames.append)
        return frames

    def test_a_press_of_home_by_default(self, ds4, recalls):
        pad = _take(ds4, key(ecodes.BTN_MODE), key(ecodes.BTN_MODE, 0))
        assert recalls == [True]
        assert pad.method_calls == []

    def test_the_chord_belongs_to_the_app_by_default(self, ds4, recalls):
        events = [key(ecodes.BTN_SELECT), key(ecodes.BTN_START), key(ecodes.BTN_START, 0)]
        pad = _take(ds4, *events)
        assert recalls == []
        assert pad.method_calls == [call.forward(event) for event in events]

    def test_a_short_press_of_a_held_home_reaches_the_app(self, ds4, recalls):
        ds4.set_app_btn_mode_trigger(Trigger.HOME_HOLD)
        pad = _take(ds4, key(ecodes.BTN_MODE), key(ecodes.BTN_MODE, 0))
        assert recalls == []
        assert pad.method_calls == [call.click(ecodes.BTN_MODE)]

    def test_home_belongs_to_the_app_when_the_chord_is_chosen(self, ds4, recalls):
        ds4.set_app_btn_mode_trigger(Trigger.SELECT_START_PRESS)
        events = [key(ecodes.BTN_MODE), key(ecodes.BTN_MODE, 0)]
        pad = _take(ds4, *events)
        assert recalls == []
        assert pad.method_calls == [call.forward(event) for event in events]

    def test_the_chosen_chord_recalls_and_keeps_its_last_button(self, ds4, recalls):
        ds4.set_app_btn_mode_trigger(Trigger.SELECT_START_PRESS)
        frames = self._frames(ds4)
        select = key(ecodes.BTN_SELECT)
        pad = _take(ds4, select, key(ecodes.BTN_START), key(ecodes.BTN_START, 0))
        ds4._finish_frame()
        assert recalls == [True]
        assert pad.method_calls == [call.forward(select)]
        assert [(frame.pressed, frame.released) for frame in frames] == [([PadButton.SELECT], [])]

    def test_a_chord_let_go_too_early_is_replayed_for_the_app(self, ds4, recalls):
        ds4.set_app_btn_mode_trigger(Trigger.SELECT_START_HOLD)
        frames = self._frames(ds4)
        select = key(ecodes.BTN_SELECT)
        pad = _take(ds4, select)
        ds4._finish_frame()
        pad = _take(ds4, key(ecodes.BTN_START), key(ecodes.BTN_START, 0))
        assert recalls == []
        assert pad.method_calls == [call.click(ecodes.BTN_START)]
        assert [(frame.pressed, frame.released) for frame in frames] == [
            ([PadButton.SELECT], []), ([PadButton.START], []), ([], [PadButton.START])]

    @pytest.mark.parametrize("chosen, codes, expected", [
        (Trigger.HOME_PRESS, (ecodes.BTN_MODE,), [True]),
        (Trigger.HOME_PRESS, (ecodes.BTN_SELECT, ecodes.BTN_START), []),
        (Trigger.SELECT_START_PRESS, (ecodes.BTN_MODE,), []),
        (Trigger.SELECT_START_PRESS, (ecodes.BTN_SELECT, ecodes.BTN_START), [True]),
    ])
    def test_only_the_chosen_shortcut_works_over_kasual_desktop(self, ds4, recalls, chosen, codes, expected):
        ds4._recall_shortcut.choose(chosen)
        ds4.push_handler(lambda _event: None)
        pad = _take(ds4, *map(key, codes))
        assert recalls == expected
        assert pad.method_calls == []

    def test_a_new_global_choice_works_at_once(self, ds4, recalls):
        ds4._recall_shortcut.choose(Trigger.SELECT_START_PRESS)
        _take(ds4, key(ecodes.BTN_MODE))
        assert recalls == []
        _take(ds4, key(ecodes.BTN_SELECT), key(ecodes.BTN_START))
        assert recalls == [True]


    def test_a_direction_completes_an_own_combination_and_still_reaches_the_app(self, ds4, recalls):
        ds4._recall_shortcut.choose(OwnTrigger(frozenset({RecallButton.LB, RecallButton.DOWN}), False))
        events = [key(ecodes.BTN_TL), axis(ecodes.ABS_HAT0Y, 1)]
        pad = _take(ds4, *events)
        ds4._finish_frame()
        assert recalls == [True]
        assert pad.method_calls == [call.forward(event) for event in events]

    def test_heard_buttons_neither_navigate_nor_recall(self, ds4, recalls):
        received, held = [], []
        ds4.push_handler(received.append)
        ds4.hear_held_buttons(ds4.top_handler(), held.append)
        _take(ds4, key(ecodes.BTN_MODE), key(ecodes.BTN_MODE, 0), key(ecodes.BTN_TL))
        ds4._finish_frame()
        assert held == [{RecallButton.HOME}, frozenset(), {RecallButton.LB}]
        assert (received, recalls) == ([], [])


# ── Stan połączenia: odtwarzanie dla spóźnionego subskrybenta ──────────────────

class TestConnectionStateReplay:
    """Pad jest chwytany w ~ms od konstrukcji — często zanim kontroler się
    zasubskrybuje. Jednorazowy hop 'connected' nie może wtedy przepaść:
    on_connected odtwarza bieżący stan spóźnionemu subskrybentowi."""

    def test_late_subscriber_gets_replayed_connected(self, mock_gamepad, qapp):
        # Hop 'connected' pada PRZED subskrypcją (brak słuchacza).
        mock_gamepad._on_connected_hop()
        got = []
        mock_gamepad.on_connected(lambda evt: got.append(evt))
        assert got == []                 # replay jest odroczony (singleShot)
        qapp.processEvents()
        assert len(got) == 1             # dostarczony w następnym takcie pętli

    def test_replay_keeps_the_pad_family(self, mock_gamepad, qapp):
        mock_gamepad._on_connected_hop(PadFamily.PLAYSTATION)
        got = []
        mock_gamepad.on_connected(got.append)
        qapp.processEvents()
        assert got[0].family is PadFamily.PLAYSTATION

    def test_no_replay_when_never_connected(self, mock_gamepad, qapp):
        got = []
        mock_gamepad.on_connected(lambda evt: got.append(evt))
        qapp.processEvents()
        assert got == []

    def test_disconnect_clears_state_so_no_replay(self, mock_gamepad, qapp):
        mock_gamepad._on_connected_hop()
        mock_gamepad._on_disconnected_hop()
        got = []
        mock_gamepad.on_connected(lambda evt: got.append(evt))
        qapp.processEvents()
        assert got == []

    def test_live_connected_hop_still_reaches_subscriber(self, mock_gamepad):
        got = []
        mock_gamepad.on_connected(lambda evt: got.append(evt))
        mock_gamepad._on_connected_hop()   # normalna ścieżka (po subskrypcji)
        assert len(got) == 1


# ── on_activity: sygnał obecności użytkownika ─────────────────────────────────

class TestActivity:
    def test_nav_event_emits_activity(self, mock_gamepad):
        fired = []
        mock_gamepad.on_activity(lambda: fired.append(True))
        mock_gamepad._dispatch("select")
        assert fired == [True]

    def test_activity_fires_even_without_nav_handler(self, mock_gamepad):
        """Gra na pierwszym planie: stos nie konsumuje eventu, aktywność i tak jest."""
        fired = []
        mock_gamepad.on_activity(lambda: fired.append(True))
        assert mock_gamepad.top_handler() is None
        mock_gamepad._dispatch("up")
        assert fired == [True]

    def test_btn_mode_emits_activity(self, mock_gamepad):
        fired = []
        mock_gamepad.on_activity(lambda: fired.append(True))
        mock_gamepad._on_btn_mode_hop()
        assert fired == [True]

    def test_connect_emits_activity(self, mock_gamepad):
        fired = []
        mock_gamepad.on_activity(lambda: fired.append(True))
        mock_gamepad._on_connected_hop()
        assert fired == [True]

    def test_disconnect_does_not_emit_activity(self, mock_gamepad):
        fired = []
        mock_gamepad.on_activity(lambda: fired.append(True))
        mock_gamepad._on_disconnected_hop()
        assert fired == []

    def test_unsubscribe_stops_activity(self, mock_gamepad):
        fired = []
        unsubscribe = mock_gamepad.on_activity(lambda: fired.append(True))
        unsubscribe()
        mock_gamepad._dispatch("select")
        assert fired == []
