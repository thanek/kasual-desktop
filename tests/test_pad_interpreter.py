"""PadInterpreter: normalized pad input in, navigation events out."""

import pytest

from kasual_kit.direction_repeat import DirectionRepeat
from kasual_kit.pad_controls import PadAxis, PadButton, PadTrigger
from kasual_kit.pad_interpreter import (
    PULL_RESET, PULL_THRESHOLD, SCROLL_FIRST_REPEAT, TILT_RESET, TILT_THRESHOLD, PadInterpreter,
)
from kasual_kit.navigation import Event

FULL_TILT = 1.0
BETWEEN_RESET_AND_THRESHOLD = (TILT_RESET + TILT_THRESHOLD) / 2
CENTERED = 0.0


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class Recorder:
    def __init__(self):
        self.clock = FakeClock()
        self.events = []
        self.home_chords = 0
        self.interpreter = PadInterpreter(
            on_event=self.events.append,
            on_home_chord=self._count_home_chord,
            repeat=DirectionRepeat(now=self.clock),
        )

    def _count_home_chord(self):
        self.home_chords += 1

    def tilted(self, axis, deflection):
        self.interpreter.tilt(axis, deflection)
        self.interpreter.end_of_frame()
        return self.events


@pytest.fixture
def pad():
    return Recorder()


class TestButtons:
    @pytest.mark.parametrize("button, event", [
        (PadButton.SOUTH, Event.SELECT),
        (PadButton.EAST, Event.CANCEL),
        (PadButton.NORTH, Event.ACTIONS),
        (PadButton.TL, Event.SECTION_PREV),
        (PadButton.TR, Event.SECTION_NEXT),
        (PadButton.TL2, Event.VOLUME_DOWN),
        (PadButton.TR2, Event.VOLUME_UP),
    ])
    def test_press_emits_its_event(self, pad, button, event):
        pad.interpreter.press(button)
        assert pad.events == [event]

    def test_west_is_free(self, pad):
        pad.interpreter.press(PadButton.WEST)
        assert pad.events == []

    def test_release_emits_nothing(self, pad):
        pad.interpreter.release(PadButton.SOUTH)
        assert pad.events == []

    def test_start_alone_is_a_noop(self, pad):
        pad.interpreter.press(PadButton.START)
        assert pad.events == []
        assert pad.home_chords == 0

    def test_start_while_select_is_held_recalls_home(self, pad):
        pad.interpreter.press(PadButton.SELECT)
        pad.interpreter.press(PadButton.START)
        assert pad.home_chords == 1

    def test_start_after_select_was_released_is_a_noop(self, pad):
        pad.interpreter.press(PadButton.SELECT)
        pad.interpreter.release(PadButton.SELECT)
        pad.interpreter.press(PadButton.START)
        assert pad.home_chords == 0


class TestTilt:
    @pytest.mark.parametrize("axis, deflection, event", [
        (PadAxis.HORIZONTAL, -FULL_TILT, Event.LEFT),
        (PadAxis.HORIZONTAL, FULL_TILT, Event.RIGHT),
        (PadAxis.VERTICAL, -FULL_TILT, Event.UP),
        (PadAxis.VERTICAL, FULL_TILT, Event.DOWN),
    ])
    def test_tilt_past_threshold_moves(self, pad, axis, deflection, event):
        assert pad.tilted(axis, deflection) == [event]

    def test_waits_for_the_end_of_the_frame(self, pad):
        pad.interpreter.tilt(PadAxis.HORIZONTAL, FULL_TILT)
        assert pad.events == []
        pad.interpreter.end_of_frame()
        assert pad.events == [Event.RIGHT]

    def test_held_tilt_does_not_move_again(self, pad):
        pad.tilted(PadAxis.HORIZONTAL, FULL_TILT)
        assert pad.tilted(PadAxis.HORIZONTAL, 0.9) == [Event.RIGHT]

    def test_between_reset_and_threshold_is_dead(self, pad):
        assert pad.tilted(PadAxis.HORIZONTAL, BETWEEN_RESET_AND_THRESHOLD) == []

    def test_recentering_lets_the_same_direction_move_again(self, pad):
        pad.tilted(PadAxis.HORIZONTAL, FULL_TILT)
        pad.tilted(PadAxis.HORIZONTAL, CENTERED)
        assert pad.tilted(PadAxis.HORIZONTAL, FULL_TILT) == [Event.RIGHT, Event.RIGHT]

    def test_flicking_across_moves_the_other_way(self, pad):
        pad.tilted(PadAxis.HORIZONTAL, FULL_TILT)
        assert pad.tilted(PadAxis.HORIZONTAL, -FULL_TILT) == [Event.RIGHT, Event.LEFT]

    def test_one_frame_emits_each_direction_once(self, pad):
        pad.interpreter.tilt(PadAxis.HORIZONTAL, FULL_TILT)
        pad.interpreter.tilt(PadAxis.HORIZONTAL, CENTERED)
        pad.interpreter.tilt(PadAxis.HORIZONTAL, FULL_TILT)
        pad.interpreter.end_of_frame()
        assert pad.events == [Event.RIGHT]

    def test_diagonal_moves_both_ways(self, pad):
        pad.interpreter.tilt(PadAxis.HORIZONTAL, -FULL_TILT)
        pad.interpreter.tilt(PadAxis.VERTICAL, -FULL_TILT)
        pad.interpreter.end_of_frame()
        assert pad.events == [Event.LEFT, Event.UP]


class TestRepeat:
    def test_held_direction_repeats_after_the_delay(self, pad):
        pad.tilted(PadAxis.HORIZONTAL, FULL_TILT)
        pad.clock.t = 10.0
        pad.interpreter.emit_due_repeat()
        assert pad.events == [Event.RIGHT, Event.RIGHT]

    def test_recentered_direction_does_not_repeat(self, pad):
        pad.tilted(PadAxis.HORIZONTAL, FULL_TILT)
        pad.tilted(PadAxis.HORIZONTAL, CENTERED)
        pad.clock.t = 10.0
        pad.interpreter.emit_due_repeat()
        assert pad.events == [Event.RIGHT]

    def test_timeout_shrinks_while_a_repeat_is_pending(self, pad):
        pad.tilted(PadAxis.HORIZONTAL, FULL_TILT)
        assert pad.interpreter.repeat_timeout(5.0) < 5.0

    def test_reset_forgets_the_held_direction(self, pad):
        pad.tilted(PadAxis.HORIZONTAL, FULL_TILT)
        pad.interpreter.reset()
        pad.clock.t = 10.0
        pad.interpreter.emit_due_repeat()
        assert pad.tilted(PadAxis.HORIZONTAL, FULL_TILT) == [Event.RIGHT, Event.RIGHT]


class TestScroll:
    def _repeats_within(self, pad, seconds):
        pad.clock.t = SCROLL_FIRST_REPEAT
        pad.interpreter.emit_due_repeat()
        while pad.clock.t < SCROLL_FIRST_REPEAT + seconds:
            pad.clock.t += 0.01
            pad.interpreter.emit_due_repeat()
        return len(pad.events) - 1

    @pytest.mark.parametrize("deflection, event", [
        (-FULL_TILT, Event.SCROLL_UP), (FULL_TILT, Event.SCROLL_DOWN),
    ])
    def test_the_right_stick_scrolls(self, pad, deflection, event):
        assert pad.tilted(PadAxis.SCROLL, deflection) == [event]

    def test_starts_repeating_sooner_than_the_cursor(self, pad):
        pad.tilted(PadAxis.SCROLL, FULL_TILT)
        pad.clock.t = SCROLL_FIRST_REPEAT
        pad.interpreter.emit_due_repeat()
        assert pad.events == [Event.SCROLL_DOWN, Event.SCROLL_DOWN]

    def test_a_deeper_tilt_scrolls_faster(self, pad):
        pad.tilted(PadAxis.SCROLL, 0.5)
        gentle = self._repeats_within(pad, 1.0)
        fast = Recorder()
        fast.tilted(PadAxis.SCROLL, FULL_TILT)
        assert self._repeats_within(fast, 1.0) > 2 * gentle

    def test_tilting_deeper_while_held_speeds_up(self, pad):
        pad.tilted(PadAxis.SCROLL, 0.5)
        pad.tilted(PadAxis.SCROLL, FULL_TILT)
        assert pad.events == [Event.SCROLL_DOWN]
        assert self._repeats_within(pad, 1.0) >= 20

    def test_does_not_set_the_pace_of_the_cursor(self, pad):
        pad.tilted(PadAxis.SCROLL, FULL_TILT)
        pad.tilted(PadAxis.VERTICAL, FULL_TILT)
        pad.tilted(PadAxis.SCROLL, 0.95)
        pad.clock.t = 10.0
        pad.interpreter.emit_due_repeat()
        pad.clock.t = 10.05
        pad.interpreter.emit_due_repeat()
        assert pad.events == [Event.SCROLL_DOWN, Event.DOWN, Event.DOWN]


class TestPull:
    def test_pull_past_threshold_changes_the_volume_once(self, pad):
        pad.interpreter.pull(PadTrigger.LEFT, 1.0)
        pad.interpreter.pull(PadTrigger.LEFT, 0.9)
        assert pad.events == [Event.VOLUME_DOWN]

    def test_right_trigger_turns_it_up(self, pad):
        pad.interpreter.pull(PadTrigger.RIGHT, 1.0)
        assert pad.events == [Event.VOLUME_UP]

    def test_light_pull_does_nothing(self, pad):
        pad.interpreter.pull(PadTrigger.LEFT, (PULL_RESET + PULL_THRESHOLD) / 2)
        assert pad.events == []

    def test_letting_go_rearms_it(self, pad):
        pad.interpreter.pull(PadTrigger.LEFT, 1.0)
        pad.interpreter.pull(PadTrigger.LEFT, 0.0)
        pad.interpreter.pull(PadTrigger.LEFT, 1.0)
        assert pad.events == [Event.VOLUME_DOWN, Event.VOLUME_DOWN]

    def test_trigger_resting_at_minus_one_counts_as_let_go(self, pad):
        pad.interpreter.pull(PadTrigger.LEFT, 1.0)
        pad.interpreter.pull(PadTrigger.LEFT, -1.0)
        pad.interpreter.pull(PadTrigger.LEFT, 1.0)
        assert pad.events == [Event.VOLUME_DOWN, Event.VOLUME_DOWN]
