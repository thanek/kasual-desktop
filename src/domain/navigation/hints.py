"""Gamepad control hints shown along the bottom of the Desktop.

Labels are English source strings harvested by pylupdate6 from the literal
``translate("HintBar", ...)`` calls at import time and re-translated at render,
so those calls must stay literal.
"""

from __future__ import annotations

from dataclasses import replace

from domain.shared.i18n import translate
from kasual_kit.hints import Button, ButtonHint, Direction, Hints

_NAVIGATE = translate("HintBar", "Navigate")
_ADJUST   = translate("HintBar", "Adjust")
_MOVE     = translate("HintBar", "Move")

_SECTION = ButtonHint(Button.LB, translate("HintBar", "Section")), \
           ButtonHint(Button.RB, translate("HintBar", "Section"))
_VOLUME  = ButtonHint(Button.LT, translate("HintBar", "Volume")), \
           ButtonHint(Button.RT, translate("HintBar", "Volume"))

_HOME_MENU = ButtonHint(Button.HOME, translate("HintBar", "Show/Hide menu"))

TILES = Hints(
    directions=(Direction.LEFT, Direction.RIGHT, Direction.UP),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.Y, translate("HintBar", "Actions")),
    ),
)

TILES_ADD = Hints(
    directions=(Direction.LEFT, Direction.RIGHT, Direction.UP),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
    ),
)

LIBRARY = Hints(
    directions=(Direction.LEFT, Direction.RIGHT, Direction.UP, Direction.DOWN),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Launch")),
        ButtonHint(Button.Y, translate("HintBar", "Actions")),
    ),
    bumpers=_SECTION,
)


def with_shelves_below(tiles: Hints) -> Hints:
    return replace(tiles, directions=(*tiles.directions, Direction.DOWN), bumpers=_SECTION)


MOVE = Hints(
    directions=(Direction.LEFT, Direction.RIGHT),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Confirm")),
        ButtonHint(Button.B, translate("HintBar", "Cancel")),
    ),
    nav_label=_MOVE,
)

TOPBAR = Hints(
    directions=(Direction.LEFT, Direction.RIGHT, Direction.DOWN),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
    ),
)

TOPBAR_POWER = Hints(
    directions=(Direction.LEFT, Direction.RIGHT, Direction.DOWN),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.Y, translate("HintBar", "Options")),
    ),
)

OVERLAY_MENU = Hints(
    directions=(Direction.UP, Direction.DOWN),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.B, translate("HintBar", "Back")),
    ),
)

TILE_POPOVER = Hints(
    directions=(Direction.UP, Direction.DOWN),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.Y, translate("HintBar", "Close menu")),
        ButtonHint(Button.B, translate("HintBar", "Back")),
    ),
)

TILE_SETTINGS = Hints(
    directions=(Direction.LEFT, Direction.RIGHT, Direction.UP, Direction.DOWN),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.B, translate("HintBar", "Close")),
    ),
    bumpers=_SECTION,
)

ADD_APP = Hints(
    directions=(Direction.UP, Direction.DOWN),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.B, translate("HintBar", "Close")),
    ),
    bumpers=_SECTION,
)

CONFIRM = Hints(
    directions=(Direction.LEFT, Direction.RIGHT),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.B, translate("HintBar", "Cancel")),
    ),
)

NOTIFICATIONS = Hints(
    directions=(Direction.UP, Direction.DOWN),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.B, translate("HintBar", "Close")),
    ),
)

CONFIGURATION_SECTIONS = Hints(
    directions=(Direction.UP, Direction.DOWN),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.B, translate("HintBar", "Close")),
    ),
)

CONFIGURATION = Hints(
    directions=(Direction.UP, Direction.DOWN),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.B, translate("HintBar", "Back")),
    ),
    bumpers=_SECTION,
)

CONFIGURATION_WITH_OPTIONS = Hints(
    directions=(Direction.UP, Direction.DOWN, Direction.LEFT, Direction.RIGHT),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.Y, translate("HintBar", "Options")),
        ButtonHint(Button.B, translate("HintBar", "Back")),
    ),
    bumpers=_SECTION,
)

CONFIGURATION_SWITCH_WITH_OPTIONS = replace(
    CONFIGURATION_WITH_OPTIONS,
    actions=tuple(replace(hint, pad_only=hint.button is Button.Y)
                  for hint in CONFIGURATION_WITH_OPTIONS.actions),
)

CONFIGURATION_WITH_BUTTONS = Hints(
    directions=(Direction.UP, Direction.DOWN, Direction.LEFT, Direction.RIGHT),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.B, translate("HintBar", "Back")),
    ),
    bumpers=_SECTION,
)

ANIMATION_SETTINGS = Hints(
    directions=(Direction.UP, Direction.DOWN, Direction.LEFT, Direction.RIGHT),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.B, translate("HintBar", "Back")),
    ),
)

ANIMATION_SLIDER = Hints(
    directions=(Direction.UP, Direction.DOWN),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.B, translate("HintBar", "Back")),
    ),
    nav_label=_NAVIGATE,
    adjust=(Direction.LEFT, Direction.RIGHT),
    adjust_label=_ADJUST,
)

CONFIGURATION_SLIDER = Hints(
    directions=(Direction.UP, Direction.DOWN),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.B, translate("HintBar", "Back")),
    ),
    nav_label=_NAVIGATE,
    adjust=(Direction.LEFT, Direction.RIGHT),
    adjust_label=_ADJUST,
    bumpers=_SECTION,
)

FILE_PICKER = Hints(
    directions=(Direction.UP, Direction.DOWN),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.B, translate("HintBar", "Close")),
        ButtonHint(Button.Y, translate("HintBar", "Folder up")),
    ),
)

SOUND_CREDITS = Hints(
    directions=(),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.B, translate("HintBar", "Close")),
    ),
)

SHORTCUT_RECORDER = Hints(
    directions=(),
    overlay=None,
    actions=(
        ButtonHint(Button.B, translate("HintBar", "Cancel")),
    ),
)

NETWORK = Hints(
    directions=(),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.B, translate("HintBar", "Close")),
    ),
)

# ── Home Overlay — zoned hint bars ───────────────────────────────────────────

# No A: sliders commit live.
OVERLAY_QUICK = Hints(
    directions=(Direction.UP, Direction.DOWN),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.B, translate("HintBar", "Close")),
    ),
    nav_label=_NAVIGATE,
    adjust=(Direction.LEFT, Direction.RIGHT),
    adjust_label=_ADJUST,
    bumpers=_SECTION,
    triggers=_VOLUME,
)

OVERLAY_ACTIONS = Hints(
    directions=(Direction.UP, Direction.DOWN),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.B, translate("HintBar", "Close")),
    ),
    bumpers=_SECTION,
    triggers=_VOLUME,
)

OVERLAY_HEADER = Hints(
    directions=(Direction.LEFT, Direction.RIGHT, Direction.DOWN),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.B, translate("HintBar", "Close")),
    ),
    bumpers=_SECTION,
    triggers=_VOLUME,
)

# Only the header's Power button opens a chooser on Y — the other header
# buttons (Network, Notifications) have no such secondary action.
OVERLAY_HEADER_POWER = Hints(
    directions=(Direction.LEFT, Direction.RIGHT, Direction.DOWN),
    overlay=_HOME_MENU,
    actions=(
        ButtonHint(Button.A, translate("HintBar", "Select")),
        ButtonHint(Button.Y, translate("HintBar", "Options")),
        ButtonHint(Button.B, translate("HintBar", "Close")),
    ),
    bumpers=_SECTION,
    triggers=_VOLUME,
)
