"""What a screen tells the player its pad does: buttons by position, and the directions."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Direction(StrEnum):
    UP    = "up"
    DOWN  = "down"
    LEFT  = "left"
    RIGHT = "right"


class Button(StrEnum):
    A     = "a"
    B     = "b"
    X     = "x"
    Y     = "y"
    START = "start"
    HOME  = "home"
    LB    = "lb"
    RB    = "rb"
    LT    = "lt"
    RT    = "rt"


@dataclass(frozen=True)
class ButtonHint:
    button: Button
    label:  str


@dataclass(frozen=True)
class Hints:
    directions: tuple[Direction, ...]
    overlay:    ButtonHint | None
    actions:    tuple[ButtonHint, ...]
    nav_label:  str = "Navigate"
    bumpers:    tuple[ButtonHint, ...] = ()
    triggers:   tuple[ButtonHint, ...] = ()
    adjust:       tuple[Direction, ...] = ()
    adjust_label: str = "Adjust"
