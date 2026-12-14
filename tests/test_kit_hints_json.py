"""Hints cross the session bus as JSON and survive the trip, skipping controls the reader does not know."""

import json

from kasual_kit.hints import Button, ButtonHint, Direction, Hints

FULL = Hints(
    directions=(Direction.LEFT, Direction.RIGHT),
    overlay=ButtonHint(Button.HOME, "Menu"),
    actions=(ButtonHint(Button.A, "Open"), ButtonHint(Button.B, "Back"), ButtonHint(Button.X, "Search", "Q")),
    nav_label="Seek",
    bumpers=(ButtonHint(Button.LB, "File"), ButtonHint(Button.RB, "File")),
    triggers=(ButtonHint(Button.LT, "Zoom"), ButtonHint(Button.RT, "Zoom")),
    adjust=(Direction.UP,),
    adjust_label="Volume",
)


def test_hints_survive_the_trip():
    assert Hints.from_json(FULL.to_json()) == FULL


def test_hints_without_an_overlay_survive_the_trip():
    bare = Hints(directions=(), overlay=None, actions=())
    assert Hints.from_json(bare.to_json()) == bare


def test_controls_from_a_newer_sender_are_skipped():
    fields = json.loads(FULL.to_json())
    fields["actions"].append({"button": "paddle", "label": "Jump"})
    fields["directions"].append("sideways")
    hints = Hints.from_json(json.dumps(fields))
    assert hints.actions == FULL.actions
    assert hints.directions == FULL.directions
