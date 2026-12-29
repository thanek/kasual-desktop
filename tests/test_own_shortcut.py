import pytest

from domain.input.own_shortcut import (
    Refusal, ShortcutRecording, refusal_of, shortcut_from, stored_name, ways_to_use,
)
from domain.input.recall_buttons import DpadDirections, RecallButton
from domain.input.recall_shortcut import refusal_label
from domain.input.vocabulary import OwnTrigger, Trigger
from kasual_kit.pad_frame import PadAnalog

HOME, SELECT, START = RecallButton.HOME, RecallButton.SELECT, RecallButton.START
LB, RB, L3, R3 = RecallButton.LB, RecallButton.RB, RecallButton.L3, RecallButton.R3
A, B, X, Y = RecallButton.A, RecallButton.B, RecallButton.X, RecallButton.Y
UP, DOWN, LEFT = RecallButton.UP, RecallButton.DOWN, RecallButton.LEFT


class TestRules:
    @pytest.mark.parametrize("buttons, refusal", [
        ({HOME, START}, Refusal.HOME_WITH_OTHERS),
        ({A}, Refusal.DRIVES_KASUAL_DESKTOP),
        ({B, START}, Refusal.DRIVES_KASUAL_DESKTOP),
        ({UP, Y}, Refusal.DRIVES_KASUAL_DESKTOP),
        ({LB, RB, L3, R3}, Refusal.TOO_MANY_BUTTONS),
        ({UP, LEFT, START}, Refusal.TWO_DIRECTIONS),
        ({DOWN}, Refusal.DIRECTION_ALONE),
        ({LB}, Refusal.SHOULDER_ALONE),
    ])
    def test_refused(self, buttons, refusal):
        assert refusal_of(frozenset(buttons)) is refusal
        assert ways_to_use(frozenset(buttons)) == ()

    @pytest.mark.parametrize("button", [START, SELECT, X, L3, R3])
    def test_a_single_button_can_only_be_held(self, button):
        assert [way.is_hold for way in ways_to_use(frozenset({button}))] == [True]

    @pytest.mark.parametrize("buttons", [{HOME}, {LB, RB}, {SELECT, DOWN}, {LB, X, UP}])
    def test_the_rest_can_be_pressed_or_held(self, buttons):
        assert [way.is_hold for way in ways_to_use(frozenset(buttons))] == [False, True]

    def test_what_is_on_the_list_already_is_not_an_own_shortcut(self):
        assert ways_to_use(frozenset({SELECT, START})) == (Trigger.SELECT_START_PRESS, Trigger.SELECT_START_HOLD)

    def test_every_refusal_is_explained(self):
        assert len({refusal_label(refusal) for refusal in Refusal}) == len(Refusal)


class TestStoredName:
    @pytest.mark.parametrize("shortcut", [
        *Trigger, OwnTrigger(frozenset({L3}), True), OwnTrigger(frozenset({DOWN, LB}), False)])
    def test_is_read_back(self, shortcut):
        assert shortcut_from(stored_name(shortcut)) == shortcut

    def test_does_not_depend_on_the_order_of_pressing(self):
        assert stored_name(OwnTrigger(frozenset({DOWN, LB}), True)) == "LB+DOWN_HOLD"

    @pytest.mark.parametrize("stored", [None, 7, "", "nonsense", "L3_PRESS", "L3_TAP", "A_HOLD", "LB+PADDLE1_HOLD"])
    def test_anything_else_is_no_shortcut(self, stored):
        assert shortcut_from(stored) is None


class TestRecording:
    def test_ends_with_all_that_was_down_once_everything_is_released(self):
        recording = ShortcutRecording()
        assert recording.take(frozenset({LB})) is None
        assert recording.take(frozenset({LB, DOWN})) is None
        assert recording.take(frozenset({DOWN})) is None
        assert recording.take(frozenset()) == {LB, DOWN}
        assert recording.heard == frozenset()

    @pytest.mark.parametrize("held, backs_out", [({B}, True), ({LB, B}, False), ({LB}, False)])
    def test_only_b_alone_backs_out(self, held, backs_out):
        recording = ShortcutRecording()
        recording.take(frozenset(held))
        assert recording.is_backing_out is backs_out


class TestDpadDirections:
    def test_going_straight_across_releases_the_first_direction(self):
        dpad = DpadDirections()
        assert dpad.changes({PadAnalog.DPAD_Y: -1.0}) == [(UP, True)]
        assert dpad.changes({PadAnalog.DPAD_Y: -1.0}) == []
        assert dpad.changes({PadAnalog.DPAD_Y: 1.0}) == [(UP, False), (DOWN, True)]
        assert dpad.changes({PadAnalog.DPAD_Y: 0.0}) == [(DOWN, False)]

    def test_the_stick_is_no_dpad(self):
        assert DpadDirections().changes({PadAnalog.LEFT_Y: 1.0}) == []
