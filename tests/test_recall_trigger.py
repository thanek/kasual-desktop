"""RecallTrigger and RecallChords: when a press recalls the Home menu, and what the app gets of it."""

import pytest

from domain.input.recall import Forwarding, RecallChords, RecallTrigger
from domain.input.vocabulary import RecallKeys, Trigger
from kasual_kit.pad_controls import PadButton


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
        RecallKeys.HOME,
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


# ── Kasual active overrides the policy ───────────────────────────────────────

class TestKasualActive:
    def test_hold_policy_recalls_immediately_when_kasual_active(self):
        trig, recalls, timers = _make()
        trig.press(kasual_active=True, trigger=Trigger.HOME_HOLD)
        assert recalls == [True]
        assert timers == []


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

    def test_home_still_recalls_over_kasual_desktop(self):
        trig, recalls, _ = _make()
        assert trig.press(kasual_active=True, trigger=Trigger.SELECT_START_HOLD) is Forwarding.HELD_BACK
        assert recalls == [True]


SELECT, START = PadButton.SELECT, PadButton.START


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

    @pytest.mark.parametrize("trigger", list(Trigger))
    def test_over_kasual_desktop_the_chord_always_recalls_at_once(self, trigger):
        chords = Chords(trigger, kasual_active=True)
        chords.press(SELECT)
        chords.press(START)
        assert chords.recalls == [True]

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
