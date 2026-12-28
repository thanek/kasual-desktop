"""Gamepad event types — framework-agnostic dataclasses carrying event data."""

from dataclasses import dataclass

from kasual_kit.pad_controls import PadFamily


@dataclass(frozen=True)
class BtnModePressed:
    """BTN_MODE (or a chord that stands in for it) was activated."""


@dataclass(frozen=True)
class GamepadConnected:
    """A gamepad device was detected and grabbed."""

    family: PadFamily = PadFamily.XBOX


@dataclass(frozen=True)
class GamepadDisconnected:
    """The active gamepad device was lost (unplugged / read error)."""
