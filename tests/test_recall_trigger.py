"""RecallTrigger and RecallChords: when a press recalls the Home menu, and what the app gets of it."""

import pytest

from domain.input.recall import Forwarding, RecallChords, RecallTrigger
from domain.input.vocabulary import HOME_ALONE, OwnTrigger, Trigger
from domain.input.recall_buttons import RecallButton


class FakeTimer:
    """Stand-in for threading.Timer — records start/cancel, fires on demand."""

    def __init__(self, seconds, callback):
        self.seconds   = seconds
        self.callback  = callback
        self.started   = False
        self.cancelled = False

    def start(self):
        self.started = True

    def cancel(self):
        self.cancelled = True

    def fire(self):
        self.callback()


def _make(hold_seconds=1.0):
    recalls = []
    timers  = []

    def factory(seconds, callback):
        t = FakeTimer(seconds, callback)
        timers.append(t)
        return t

    trig = RecallTrigger(
        HOME_ALONE,
        on_recall=lambda: recalls.append(True),
        hold_seconds=hold_seconds,
        timer_factory=factory,
    )
    return trig, recalls, timers


# ── A press ────────────────────────────────────────────────────────────

class TestClick:
    def test_press_recalls_immediately(self):
        trig, recalls, timers = _make()
        trig.press(kasual_active=False, trigger=Trigger.HOME_PRESS)
        assert recalls == [True]
        assert timers == []          # no hold timer armed

    def test_release_after_click_does_not_forward(self):
        trig, _, _ = _make()
        trig.press(kasual_active=False, trigger=Trigger.HOME_PRESS)
        assert trig.release(suppressed=False) is Forwarding.HELD_BACK


# ── Kasual Desktop's own screens go by the same shortcut ───────────────────────────────────────

class TestKasualActive:
    def test_a_hold_is_needed_there_too(self):
        trig, recalls, timers = _make()
        trig.press(kasual_active=True, trigger=Trigger.HOME_HOLD)
        assert recalls == []
        timers[0].fire()
        assert recalls == [True]


# ── A hold ───────────────────────────────────────────────────────────

class TestHold:
    def test_press_arms_timer_does_not_recall_yet(self):
        trig, recalls, timers = _make(hold_seconds=1.0)
        trig.press(kasual_active=False, trigger=Trigger.HOME_HOLD)
        assert recalls == []
        assert len(timers) == 1
        assert timers[0].started is True
        assert timers[0].seconds == 1.0

    def test_held_past_threshold_recalls(self):
        trig, recalls, timers = _make()
        trig.press(kasual_active=False, trigger=Trigger.HOME_HOLD)
        timers[0].fire()             # hold threshold elapsed
        assert recalls == [True]

    def test_short_release_cancels_timer_and_forwards(self):
        trig, recalls, timers = _make()
        trig.press(kasual_active=False, trigger=Trigger.HOME_HOLD)
        forward = trig.release(suppressed=False)
        assert recalls == []         # never recalled
        assert timers[0].cancelled is True
        assert forward is Forwarding.AS_A_CLICK       # short press → forward to foreground app

    def test_release_after_hold_fired_does_not_forward(self):
        trig, recalls, timers = _make()
        trig.press(kasual_active=False, trigger=Trigger.HOME_HOLD)
        timers[0].fire()
        assert trig.release(suppressed=False) is Forwarding.HELD_BACK


# ── Suppression (our UI in control) blocks the forward ───────────────────────

class TestSuppressed:
    def test_short_release_while_suppressed_does_not_forward(self):
        trig, _, timers = _make()
        trig.press(kasual_active=False, trigger=Trigger.HOME_HOLD)
        assert trig.release(suppressed=True) is Forwarding.HELD_BACK
        assert timers[0].cancelled is True


# ── cancel() — refresh / disconnect ──────────────────────────────────────────

class TestCancel:
    def test_cancel_disarms_pending_timer(self):
        trig, recalls, timers = _make()
        trig.press(kasual_active=False, trigger=Trigger.HOME_HOLD)
        trig.cancel()
        assert timers[0].cancelled is True

    def test_after_cancel_next_short_release_forwards(self):
        trig, _, timers = _make()
        trig.press(kasual_active=False, trigger=Trigger.HOME_HOLD)
        trig.cancel()
        # a fresh press/release cycle behaves normally
        trig.press(kasual_active=False, trigger=Trigger.HOME_HOLD)
        assert trig.release(suppressed=False) is Forwarding.AS_A_CLICK


class TestAnotherShortcut:
    def test_home_belongs_to_the_app(self):
        trig, recalls, timers = _make()
        assert trig.press(kasual_active=False, trigger=Trigger.SELECT_START_HOLD) is Forwarding.AS_IT_HAPPENS
        assert trig.release(suppressed=False) is Forwarding.AS_IT_HAPPENS
        assert (recalls, timers) == ([], [])

    def test_home_does_nothing_over_kasual_desktop(self):
        trig, recalls, timers = _make()
        trig.press(kasual_active=True, trigger=Trigger.SELECT_START_HOLD)
        assert (recalls, timers) == ([], [])


SELECT, START = RecallButton.SELECT, RecallButton.START


class Chords:
    def __init__(self, trigger, kasual_active=False):
        self.recalls = []
        self.timers = []
        self._trigger = trigger
        self._kasual_active = kasual_active
        self._chords = RecallChords(lambda: self.recalls.append(True), timer_factory=self._timer)

    def _timer(self, seconds, callback):
        self.timers.append(FakeTimer(seconds, callback))
        return self.timers[-1]

    def press(self, button):
        return self._chords.press(button, kasual_active=self._kasual_active, trigger=self._trigger)

    def release(self, button):
        return self._chords.release(button, suppressed=self._kasual_active)

    def cancel(self):
        self._chords.cancel()

    def hand_the_screen_to(self, *, kasual_active):
        self._kasual_active = kasual_active


class TestChords:
    @pytest.mark.parametrize("first, last", [(SELECT, START), (START, SELECT)])
    def test_the_button_completing_a_pressed_chord_recalls_and_is_held_back(self, first, last):
        chords = Chords(Trigger.SELECT_START_PRESS)
        assert chords.press(first) is Forwarding.AS_IT_HAPPENS
        assert chords.press(last) is Forwarding.HELD_BACK
        assert chords.recalls == [True]
        assert chords.release(last) is Forwarding.HELD_BACK
        assert chords.release(first) is Forwarding.AS_IT_HAPPENS

    def test_a_held_chord_recalls_only_after_the_hold(self):
        chords = Chords(Trigger.SELECT_START_HOLD)
        chords.press(SELECT)
        assert chords.press(START) is Forwarding.HELD_BACK
        assert chords.recalls == []
        chords.timers[0].fire()
        assert chords.recalls == [True]
        assert chords.release(START) is Forwarding.HELD_BACK

    def test_a_chord_let_go_too_early_reaches_the_app(self):
        chords = Chords(Trigger.SELECT_START_HOLD)
        chords.press(SELECT)
        chords.press(START)
        assert chords.release(START) is Forwarding.AS_A_CLICK
        assert chords.timers[0].cancelled

    def test_letting_go_of_the_earlier_button_breaks_the_hold(self):
        chords = Chords(Trigger.SELECT_START_HOLD)
        chords.press(SELECT)
        chords.press(START)
        assert chords.release(SELECT) is Forwarding.AS_IT_HAPPENS
        assert chords.timers[0].cancelled
        assert chords.release(START) is Forwarding.AS_A_CLICK

    @pytest.mark.parametrize("trigger", [Trigger.HOME_PRESS, Trigger.HOME_HOLD])
    def test_with_home_chosen_the_chord_belongs_to_the_app(self, trigger):
        chords = Chords(trigger)
        chords.press(SELECT)
        assert chords.press(START) is Forwarding.AS_IT_HAPPENS
        assert chords.release(START) is Forwarding.AS_IT_HAPPENS
        assert (chords.recalls, chords.timers) == ([], [])

    @pytest.mark.parametrize("trigger, recalls", [
        (Trigger.SELECT_START_PRESS, [True]), (Trigger.HOME_PRESS, []), (Trigger.HOME_HOLD, [])])
    def test_over_kasual_desktop_the_chord_recalls_only_when_chosen(self, trigger, recalls):
        chords = Chords(trigger, kasual_active=True)
        chords.press(SELECT)
        chords.press(START)
        assert (chords.recalls, chords.timers) == (recalls, [])

    def test_a_button_released_before_the_other_makes_no_chord(self):
        chords = Chords(Trigger.SELECT_START_PRESS)
        chords.press(SELECT)
        chords.release(SELECT)
        assert chords.press(START) is Forwarding.AS_IT_HAPPENS
        assert chords.recalls == []

    def test_a_pad_gone_with_a_button_held_leaves_no_half_of_a_chord(self):
        chords = Chords(Trigger.SELECT_START_PRESS)
        chords.press(SELECT)
        chords.cancel()
        assert chords.press(START) is Forwarding.AS_IT_HAPPENS


class TestSingleButtons:
    @pytest.mark.parametrize("trigger, button", [(Trigger.START_HOLD, START), (Trigger.SELECT_HOLD, SELECT)])
    def test_held_long_enough_recalls(self, trigger, button):
        chords = Chords(trigger)
        assert chords.press(button) is Forwarding.HELD_BACK
        assert chords.recalls == []
        chords.timers[0].fire()
        assert chords.recalls == [True]
        assert chords.release(button) is Forwarding.HELD_BACK

    def test_a_short_press_reaches_the_app(self):
        chords = Chords(Trigger.START_HOLD)
        chords.press(START)
        assert chords.release(START) is Forwarding.AS_A_CLICK

    @pytest.mark.parametrize("trigger, other", [(Trigger.START_HOLD, SELECT), (Trigger.SELECT_HOLD, START)])
    def test_the_other_button_belongs_to_the_app(self, trigger, other):
        chords = Chords(trigger)
        assert chords.press(other) is Forwarding.AS_IT_HAPPENS
        assert chords.release(other) is Forwarding.AS_IT_HAPPENS
        assert chords.timers == []

    @pytest.mark.parametrize("trigger, armed", [
        (Trigger.START_HOLD, 1), (Trigger.SELECT_HOLD, 0), (Trigger.HOME_PRESS, 0)])
    def test_over_kasual_desktop_a_button_counts_only_when_chosen(self, trigger, armed):
        chords = Chords(trigger, kasual_active=True)
        chords.press(START)
        assert (chords.recalls, len(chords.timers)) == ([], armed)

    def test_a_button_pressed_over_kasual_desktop_is_never_replayed_for_the_app(self):
        chords = Chords(Trigger.SELECT_HOLD, kasual_active=True)
        chords.press(SELECT)
        chords.hand_the_screen_to(kasual_active=False)
        assert chords.release(SELECT) is Forwarding.HELD_BACK


class TestOwnCombination:
    _TRIGGER = OwnTrigger(frozenset({RecallButton.LB, RecallButton.X, RecallButton.DOWN}), is_hold=False)

    def test_recalls_only_once_every_button_is_down(self):
        chords = Chords(self._TRIGGER)
        chords.press(RecallButton.DOWN)
        chords.press(RecallButton.LB)
        assert chords.recalls == []
        assert chords.press(RecallButton.X) is Forwarding.HELD_BACK
        assert chords.recalls == [True]

    def test_a_press_repeated_without_a_release_leaves_no_timer_behind(self):
        chords = Chords(Trigger.START_HOLD)
        chords.press(START)
        chords.press(START)
        assert [timer.cancelled for timer in chords.timers] == [True, False]
