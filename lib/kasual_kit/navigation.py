"""The navigation events a Kasual Desktop screen or bundled app reacts to."""

from enum import StrEnum


class Event(StrEnum):
    UP          = "up"
    DOWN        = "down"
    LEFT        = "left"
    RIGHT       = "right"
    SELECT      = "select"
    CANCEL      = "cancel"
    MANAGE      = "manage"
    ESCAPE_HOME = "escape_home"

    SECTION_PREV = "section_prev"
    SECTION_NEXT = "section_next"
    VOLUME_DOWN  = "volume_down"
    VOLUME_UP    = "volume_up"
    ACTIONS      = "actions"
    SCROLL_UP    = "scroll_up"
    SCROLL_DOWN  = "scroll_down"
