"""The controls of a gamepad, independent of the platform that reports them."""

from enum import Enum, StrEnum, auto


class PadButton(Enum):
    SOUTH  = auto()
    EAST   = auto()
    WEST   = auto()
    NORTH  = auto()
    TL     = auto()
    TR     = auto()
    TL2    = auto()
    TR2    = auto()
    START  = auto()
    SELECT = auto()
    THUMBL = auto()
    THUMBR = auto()


class PadAxis(Enum):
    HORIZONTAL = auto()
    VERTICAL   = auto()
    SCROLL     = auto()


class PadTrigger(Enum):
    LEFT  = auto()
    RIGHT = auto()


class PadFamily(StrEnum):
    XBOX        = "xbox"
    PLAYSTATION = "playstation"
    NINTENDO    = "nintendo"
