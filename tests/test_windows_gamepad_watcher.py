from unittest.mock import MagicMock, patch

import pytest

pytest.importorskip("pygame")

from infrastructure.windows.input import gamepad_watcher
from infrastructure.windows.input.gamepad_watcher import WindowsGamepadWatcher
from kasual_kit.navigation import Event
from kasual_kit.pad_controls import PadButton, PadFamily
from kasual_kit.pad_frame import PadAnalog, PadFrame
from domain.input.recall_buttons import RecallButton
from domain.input.vocabulary import GlobalTrigger, OwnTrigger, Trigger


@pytest.fixture
def mock_watcher(qapp, monkeypatch):
    with patch("infrastructure.windows.input.gamepad_watcher.threading.Thread"), \
         patch("infrastructure.windows.input.gamepad_watcher.SteamMenu"), \
         patch("infrastructure.windows.input.gamepad_watcher.PygamePad"):
        gw = WindowsGamepadWatcher()
    monkeypatch.setattr(gamepad_watcher, "foreground", MagicMock())
    yield gw
    gw._home.cancel()
    gw._chords.cancel()
    gw._interpreter.reset()


@pytest.fixture
def received(mock_watcher):
    received = []
    mock_watcher.push_handler(received.append)
    return received


class TestPadFrames:
    def test_button_navigates(self, mock_watcher, received, qapp):
        mock_watcher._take_frame(PadFrame(pressed=[PadButton.NORTH]))
        qapp.processEvents()
        assert received == [Event.ACTIONS]

    @pytest.mark.parametrize("button, event", [
        (PadButton.SOUTH, Event.SELECT), (PadButton.EAST, Event.CANCEL)])
    def test_confirming_and_backing_out_wait_for_the_release(
            self, mock_watcher, received, qapp, button, event):
        mock_watcher._take_frame(PadFrame(pressed=[button]))
        qapp.processEvents()
        assert received == []
        mock_watcher._take_frame(PadFrame(released=[button]))
        qapp.processEvents()
        assert received == [event]

    def test_a_press_that_began_in_an_app_is_not_acted_on_when_released(self, mock_watcher, qapp):
        mock_watcher._take_frame(PadFrame(pressed=[PadButton.EAST]))
        received = []
        mock_watcher.push_handler(received.append)
        qapp.processEvents()
        received.clear()
        mock_watcher._take_frame(PadFrame(released=[PadButton.EAST]))
        qapp.processEvents()
        assert received == []

    def test_dpad_navigates(self, mock_watcher, received, qapp):
        mock_watcher._take_frame(PadFrame(analogs={PadAnalog.DPAD_X: -1.0}))
        qapp.processEvents()
        assert received == [Event.LEFT]

    def test_trigger_changes_the_volume(self, mock_watcher, received, qapp):
        mock_watcher._take_frame(PadFrame(analogs={PadAnalog.RIGHT_TRIGGER: 0.9}))
        qapp.processEvents()
        assert received == [Event.VOLUME_UP]

    @pytest.mark.parametrize("trigger, kasual_active, recalls", [
        (Trigger.SELECT_START_PRESS, False, [True]), (Trigger.HOME_PRESS, False, []),
        (Trigger.SELECT_START_PRESS, True, [True]),
        (Trigger.HOME_PRESS, True, []), (Trigger.SELECT_START_HOLD, False, [])])
    def test_start_with_select_held_recalls_only_when_chosen(
            self, mock_watcher, qapp, trigger, kasual_active, recalls):
        fired = []
        mock_watcher.set_app_btn_mode_trigger(trigger)
        if kasual_active:
            mock_watcher.push_handler(lambda _event: None)
        mock_watcher.on_btn_mode(lambda: fired.append(True))
        mock_watcher._take_frame(PadFrame(pressed=[PadButton.SELECT]))
        mock_watcher._take_frame(PadFrame(pressed=[PadButton.START]))
        qapp.processEvents()
        assert fired == recalls


class TestBtnModeTrigger:
    def test_default_trigger_is_a_press_of_home(self, mock_watcher):
        assert mock_watcher._trigger_in_effect() == Trigger.HOME_PRESS

    def test_set_app_btn_mode_trigger_stores_value(self, mock_watcher):
        mock_watcher.set_app_btn_mode_trigger(Trigger.HOME_HOLD)
        assert mock_watcher._trigger_in_effect() == Trigger.HOME_HOLD

    def test_a_press_of_home_recalls_over_kasual_desktop(self, mock_watcher, qapp):
        fired = []
        mock_watcher.on_btn_mode(lambda: fired.append(True))
        mock_watcher.push_handler(lambda e: None)   # Kasual active
        mock_watcher.set_app_btn_mode_trigger(Trigger.HOME_PRESS)
        mock_watcher._take_guide(True)
        qapp.processEvents()
        assert fired == [True]

    def test_recall_hold_arms_when_kasual_inactive(self, mock_watcher, qapp):
        """No handler on the stack + a held Home → a press does NOT fire
        btn_mode immediately; the hold timer (in RecallTrigger) is armed."""
        fired = []
        mock_watcher.on_btn_mode(lambda: fired.append(True))
        mock_watcher.set_app_btn_mode_trigger(Trigger.HOME_HOLD)
        # Stack is empty → kasual_active=False.
        mock_watcher._take_guide(True)
        qapp.processEvents()
        assert fired == []   # hold not elapsed

    @pytest.mark.parametrize("trigger, kasual_active, watched", [
        (Trigger.HOME_HOLD, False, True), (Trigger.HOME_HOLD, True, False), (Trigger.HOME_PRESS, False, False),
        (Trigger.SELECT_START_HOLD, False, False)])
    def test_steams_answer_is_watched_only_for_a_hold_over_an_app(
            self, mock_watcher, trigger, kasual_active, watched):
        with patch.object(mock_watcher, "_steam_menu") as steam_menu:
            if kasual_active:
                mock_watcher.push_handler(lambda _event: None)
            mock_watcher.set_app_btn_mode_trigger(trigger)
            mock_watcher._take_guide(True)
        assert steam_menu.guide_went_down.called is watched

    def test_a_hold_steam_still_answers_does_not_recall(self, mock_watcher):
        longest_hold_steam_was_seen_to_answer = 1.2
        mock_watcher.set_app_btn_mode_trigger(Trigger.HOME_HOLD)
        mock_watcher._take_guide(True)
        assert mock_watcher._home._timer.interval > longest_hold_steam_was_seen_to_answer

    def test_recall_click_when_kasual_inactive(self, mock_watcher, qapp):
        """No handler on the stack + CLICK trigger → a press fires btn_mode
        immediately (the app gets the press too — cooperative controller)."""
        fired = []
        mock_watcher.on_btn_mode(lambda: fired.append(True))
        mock_watcher.set_app_btn_mode_trigger(Trigger.HOME_PRESS)
        mock_watcher._take_guide(True)
        qapp.processEvents()
        assert fired == [True]


class TestConnectionState:
    def test_pad_family_reaches_the_observers(self, mock_watcher, qapp):
        got = []
        mock_watcher.on_connected(lambda evt: got.append(evt.family))
        mock_watcher._take_connection(PadFamily.PLAYSTATION)
        qapp.processEvents()
        assert got == [PadFamily.PLAYSTATION]


class TestLifecycle:
    def test_refresh_forgets_the_held_stick(self, mock_watcher, received, qapp):
        mock_watcher._take_frame(PadFrame(analogs={PadAnalog.LEFT_X: 1.0}))
        mock_watcher.refresh()
        mock_watcher._take_frame(PadFrame(analogs={PadAnalog.LEFT_X: 1.0}))
        qapp.processEvents()
        assert received == [Event.RIGHT, Event.RIGHT]


def test_the_window_guide_was_pressed_over_stays_known_while_another_comes_forward(mock_watcher):
    gamepad_watcher.foreground.current_window.return_value = 0x20
    mock_watcher._take_guide(True)
    gamepad_watcher.foreground.current_window.return_value = 0x10
    mock_watcher._take_guide(False)
    assert mock_watcher.window_guide_was_pressed_over() == 0x20


class TestGuideInUse:
    @pytest.fixture
    def clock(self):
        with patch("infrastructure.windows.input.gamepad_watcher.time.monotonic") as monotonic:
            monotonic.return_value = 100.0
            yield monotonic

    def test_not_before_it_is_ever_pressed(self, mock_watcher, clock):
        assert not mock_watcher.guide_in_use()

    def test_for_as_long_as_it_is_held(self, mock_watcher, clock):
        mock_watcher._take_guide(True)
        clock.return_value += 60
        assert mock_watcher.guide_held() and mock_watcher.guide_in_use()

    def test_for_a_moment_after_its_release(self, mock_watcher, clock):
        mock_watcher._take_guide(True)
        mock_watcher._take_guide(False)
        assert not mock_watcher.guide_held() and mock_watcher.guide_in_use()
        clock.return_value += 2
        assert not mock_watcher.guide_in_use()

    def test_not_after_the_pad_went_away_with_it_held(self, mock_watcher, clock):
        mock_watcher._take_guide(True)
        mock_watcher._take_disconnection()
        assert not mock_watcher.guide_in_use()


class TestOwnShortcuts:
    def test_a_direction_completes_a_combination(self, mock_watcher, qapp):
        fired = []
        mock_watcher.on_btn_mode(lambda: fired.append(True))
        mock_watcher._recall_shortcut.choose(OwnTrigger(frozenset({RecallButton.L3, RecallButton.DOWN}), False))
        mock_watcher._take_frame(PadFrame(pressed=[PadButton.THUMBL]))
        mock_watcher._take_frame(PadFrame(analogs={PadAnalog.DPAD_Y: 1.0}))
        qapp.processEvents()
        assert fired == [True]


class TestHearingHeldButtons:
    @pytest.fixture
    def held(self, mock_watcher, received):
        held = []
        mock_watcher.hear_held_buttons(mock_watcher.top_handler(), held.append)
        return held

    def test_buttons_are_reported_and_neither_navigate_nor_recall(self, mock_watcher, received, held, qapp):
        fired = []
        mock_watcher.on_btn_mode(lambda: fired.append(True))
        mock_watcher._take_guide(True)
        mock_watcher._take_guide(False)
        mock_watcher._take_frame(PadFrame(pressed=[PadButton.TL]))
        mock_watcher._take_frame(PadFrame(analogs={PadAnalog.DPAD_Y: 1.0}))
        qapp.processEvents()
        assert held == [{RecallButton.HOME}, frozenset(), {RecallButton.LB}, {RecallButton.LB, RecallButton.DOWN}]
        assert (received, fired) == ([], [])

    def test_the_release_of_a_button_pressed_before_is_not_heard(self, mock_watcher, held, qapp):
        mock_watcher._take_frame(PadFrame(released=[PadButton.SOUTH]))
        qapp.processEvents()
        assert held == []

    def test_a_screen_opened_above_gets_the_pad_as_usual(self, mock_watcher, held, qapp):
        above = []
        mock_watcher.push_handler(above.append)
        mock_watcher._take_frame(PadFrame(pressed=[PadButton.NORTH]))
        qapp.processEvents()
        assert (above, held) == ([Event.ACTIONS], [])


class TestShortcutInEffect:
    def test_is_told_at_once_and_whenever_it_changes(self, mock_watcher):
        told = []
        mock_watcher.on_shortcut_in_effect(told.append)
        mock_watcher.set_app_btn_mode_trigger(Trigger.HOME_HOLD)
        mock_watcher.set_app_btn_mode_trigger(Trigger.HOME_HOLD)
        mock_watcher.set_app_btn_mode_trigger(GlobalTrigger.NOT_CHOSEN)
        mock_watcher._recall_shortcut.choose(Trigger.START_HOLD)
        assert told == [Trigger.HOME_PRESS, Trigger.HOME_HOLD, Trigger.HOME_PRESS, Trigger.START_HOLD]
        assert mock_watcher.shortcut_in_effect() is Trigger.START_HOLD

    def test_a_new_global_choice_changes_nothing_over_an_app_with_its_own(self, mock_watcher):
        mock_watcher.set_app_btn_mode_trigger(Trigger.HOME_HOLD)
        told = []
        mock_watcher.on_shortcut_in_effect(told.append)
        mock_watcher._recall_shortcut.choose(Trigger.START_HOLD)
        assert told == [Trigger.HOME_HOLD]
