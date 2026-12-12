"""An animation clock whose pace drifts between random speeds, so a repeating motion never settles into one rhythm."""

import math
import random

SLOWEST_PACE = 0.4
FASTEST_PACE = 1.9
SHORTEST_SWAY_S = 4.0
LONGEST_SWAY_S = 10.0
_STARTING_PACE = 1.0


class WanderingTempo:
    def __init__(self, chance: random.Random) -> None:
        self._chance = chance
        self._sway_began_s = 0.0
        self._progress_when_sway_began = 0.0
        self._pace_from = _STARTING_PACE
        self._pace_to = self._next_pace()
        self._sway_length_s = self._next_sway_length()

    def progress_at(self, elapsed_s: float) -> float:
        while elapsed_s >= self._sway_began_s + self._sway_length_s:
            self._begin_next_sway()
        return self._progress_when_sway_began + self._covered_since_sway_began(elapsed_s - self._sway_began_s)

    def _begin_next_sway(self) -> None:
        self._progress_when_sway_began += self._covered_since_sway_began(self._sway_length_s)
        self._sway_began_s += self._sway_length_s
        self._pace_from = self._pace_to
        self._pace_to = self._next_pace()
        self._sway_length_s = self._next_sway_length()

    def _covered_since_sway_began(self, t: float) -> float:
        length = self._sway_length_s
        eased_integral = (t - length / math.pi * math.sin(math.pi * t / length)) / 2
        return self._pace_from * t + (self._pace_to - self._pace_from) * eased_integral

    def _next_pace(self) -> float:
        return self._chance.uniform(SLOWEST_PACE, FASTEST_PACE)

    def _next_sway_length(self) -> float:
        return self._chance.uniform(SHORTEST_SWAY_S, LONGEST_SWAY_S)
