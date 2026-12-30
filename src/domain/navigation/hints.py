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

_LEFT_RIGHT      = (Direction.LEFT, Direction.RIGHT)
_LEFT_RIGHT_UP   = (*_LEFT_RIGHT, Direction.UP)
_LEFT_RIGHT_DOWN = (*_LEFT_RIGHT, Direction.DOWN)
_UP_DOWN         = (Direction.UP, Direction.DOWN)
_NOWHERE         = ()

_SELECT     = ButtonHint(Button.A, translate("HintBar", "Select"))
_LAUNCH     = ButtonHint(Button.A, translate("HintBar", "Launch"))
_CONFIRM    = ButtonHint(Button.A, translate("HintBar", "Confirm"))
_BACK       = ButtonHint(Button.B, translate("HintBar", "Back"))
_CLOSE      = ButtonHint(Button.B, translate("HintBar", "Close"))
_CANCEL     = ButtonHint(Button.B, translate("HintBar", "Cancel"))
_ACTIONS    = ButtonHint(Button.Y, translate("HintBar", "Actions"))
_OPTIONS    = ButtonHint(Button.Y, translate("HintBar", "Options"))
_CLOSE_MENU = ButtonHint(Button.Y, translate("HintBar", "Close menu"))
_FOLDER_UP  = ButtonHint(Button.Y, translate("HintBar", "Folder up"))
_HOME_MENU  = ButtonHint(Button.HOME, translate("HintBar", "Show/Hide menu"))

_SECTION = ButtonHint(Button.LB, translate("HintBar", "Section")), \
           ButtonHint(Button.RB, translate("HintBar", "Section"))
_VOLUME  = ButtonHint(Button.LT, translate("HintBar", "Volume")), \
           ButtonHint(Button.RT, translate("HintBar", "Volume"))


def _hints(directions: tuple[Direction, ...], *actions: ButtonHint, nav_label: str = _NAVIGATE) -> Hints:
    return Hints(directions, _HOME_MENU, actions, nav_label=nav_label)


def _in_sections(hints: Hints) -> Hints:
    return replace(hints, bumpers=_SECTION)


def _in_the_home_menu(hints: Hints) -> Hints:
    return replace(_in_sections(hints), triggers=_VOLUME)


def _slider(*actions: ButtonHint) -> Hints:
    return replace(_hints(_UP_DOWN, *actions), adjust=_LEFT_RIGHT, adjust_label=_ADJUST)


def with_shelves_below(tiles: Hints) -> Hints:
    return _in_sections(replace(tiles, directions=(*tiles.directions, Direction.DOWN)))


TILES        = _hints(_LEFT_RIGHT_UP, _SELECT, _ACTIONS)
TILES_ADD    = _hints(_LEFT_RIGHT_UP, _SELECT)
LIBRARY      = _in_sections(_hints((*_LEFT_RIGHT, *_UP_DOWN), _LAUNCH, _ACTIONS))
MOVE         = _hints(_LEFT_RIGHT, _CONFIRM, _CANCEL, nav_label=_MOVE)
TOPBAR       = _hints(_LEFT_RIGHT_DOWN, _SELECT)
TOPBAR_POWER = _hints(_LEFT_RIGHT_DOWN, _SELECT, _OPTIONS)

OVERLAY_MENU  = _hints(_UP_DOWN, _SELECT, _BACK)
TILE_POPOVER  = _hints(_UP_DOWN, _SELECT, _CLOSE_MENU, _BACK)
TILE_SETTINGS = _in_sections(_hints((*_LEFT_RIGHT, *_UP_DOWN), _SELECT, _CLOSE))
ADD_APP       = _in_sections(_hints(_UP_DOWN, _SELECT, _CLOSE))
CONFIRM       = _hints(_LEFT_RIGHT, _SELECT, _CANCEL)
NOTIFICATIONS = _hints(_UP_DOWN, _SELECT, _CLOSE)
NETWORK       = _hints(_NOWHERE, _SELECT, _CLOSE)

CONFIGURATION_SECTIONS     = _hints(_UP_DOWN, _SELECT, _CLOSE)
CONFIGURATION              = _in_sections(_hints(_UP_DOWN, _SELECT, _BACK))
CONFIGURATION_WITH_OPTIONS = _in_sections(_hints((*_UP_DOWN, *_LEFT_RIGHT), _SELECT, _OPTIONS, _BACK))
CONFIGURATION_SWITCH_WITH_OPTIONS = replace(
    CONFIGURATION_WITH_OPTIONS, actions=(_SELECT, replace(_OPTIONS, pad_only=True), _BACK))
CONFIGURATION_WITH_BUTTONS = _in_sections(_hints((*_UP_DOWN, *_LEFT_RIGHT), _SELECT, _BACK))
CONFIGURATION_SLIDER       = _in_sections(_slider(_BACK))
ANIMATION_SETTINGS         = _hints((*_UP_DOWN, *_LEFT_RIGHT), _SELECT, _BACK)
ANIMATION_SLIDER           = _slider(_BACK)

FILE_PICKER       = _hints(_UP_DOWN, _SELECT, _CLOSE, _FOLDER_UP)
SOUND_CREDITS     = _hints(_NOWHERE, _CLOSE)
SHORTCUT_RECORDER = replace(_hints(_NOWHERE, _CANCEL), overlay=None)

OVERLAY_QUICK        = _in_the_home_menu(_slider(_CLOSE))
OVERLAY_ACTIONS      = _in_the_home_menu(_hints(_UP_DOWN, _SELECT, _CLOSE))
OVERLAY_HEADER       = _in_the_home_menu(_hints(_LEFT_RIGHT_DOWN, _SELECT, _CLOSE))
OVERLAY_HEADER_POWER = _in_the_home_menu(_hints(_LEFT_RIGHT_DOWN, _SELECT, _OPTIONS, _CLOSE))
