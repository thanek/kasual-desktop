"""What a screen tells the player its pad does: buttons by position, and the directions."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass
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
    SELECT = "select"
    HOME  = "home"
    LB    = "lb"
    RB    = "rb"
    LT    = "lt"
    RT    = "rt"
    L3    = "l3"
    R3    = "r3"


@dataclass(frozen=True)
class ButtonHint:
    button: Button
    label:  str
    key:    str | None = None
    pad_only: bool = False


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

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @staticmethod
    def from_json(text: str) -> Hints:
        return Hints.from_fields(json.loads(text))

    @staticmethod
    def from_fields(fields: dict) -> Hints:
        overlay = _button_hints([fields["overlay"]] if fields.get("overlay") else [])
        return Hints(
            directions=_directions(fields.get("directions", ())),
            overlay=overlay[0] if overlay else None,
            actions=_button_hints(fields.get("actions", ())),
            nav_label=str(fields.get("nav_label", "Navigate")),
            bumpers=_button_hints(fields.get("bumpers", ())),
            triggers=_button_hints(fields.get("triggers", ())),
            adjust=_directions(fields.get("adjust", ())),
            adjust_label=str(fields.get("adjust_label", "Adjust")),
        )


def _directions(names: Iterable[str]) -> tuple[Direction, ...]:
    known = set(Direction)
    return tuple(Direction(name) for name in names if name in known)


def _button_hints(entries: Iterable[dict]) -> tuple[ButtonHint, ...]:
    known = set(Button)
    return tuple(ButtonHint(Button(entry["button"]), str(entry["label"]), _key(entry.get("key")))
                 for entry in entries if entry.get("button") in known)


def _key(written: object) -> str | None:
    return written if isinstance(written, str) and written else None
