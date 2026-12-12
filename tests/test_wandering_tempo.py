import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest

from domain.appearance.wandering_tempo import FASTEST_PACE, LONGEST_SWAY_S, SLOWEST_PACE, WanderingTempo

_STEP_S = 0.05
_SPAN_S = 20 * LONGEST_SWAY_S


def _paces(tempo: WanderingTempo) -> list[float]:
    steps = int(_SPAN_S / _STEP_S)
    progress = [tempo.progress_at(i * _STEP_S) for i in range(steps + 1)]
    return [(later - earlier) / _STEP_S for earlier, later in zip(progress, progress[1:])]


@pytest.fixture
def tempo():
    return WanderingTempo(random.Random(7))


def test_it_starts_at_zero(tempo):
    assert tempo.progress_at(0.0) == 0.0


def test_the_pace_stays_within_its_range(tempo):
    paces = _paces(tempo)
    assert min(paces) >= SLOWEST_PACE - 1e-6
    assert max(paces) <= FASTEST_PACE + 1e-6


def test_the_pace_changes_over_time(tempo):
    paces = _paces(tempo)
    assert max(paces) - min(paces) > (FASTEST_PACE - SLOWEST_PACE) / 3


def test_the_pace_changes_without_jumps(tempo):
    paces = _paces(tempo)
    largest_step_between_frames = max(abs(later - earlier) for earlier, later in zip(paces, paces[1:]))
    assert largest_step_between_frames < 0.05


def test_the_same_moment_reads_the_same_progress(tempo):
    first = tempo.progress_at(3.0)
    assert tempo.progress_at(3.0) == first


def test_tempos_from_different_chances_wander_differently():
    one = WanderingTempo(random.Random(1)).progress_at(_SPAN_S)
    other = WanderingTempo(random.Random(2)).progress_at(_SPAN_S)
    assert one != other
