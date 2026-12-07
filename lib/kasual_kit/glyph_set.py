"""Whose buttons the hint bar draws: those of a family of pads, or the keyboard's."""

from enum import StrEnum

from kasual_kit.pad_controls import PadFamily


class KeyboardGlyphs(StrEnum):
    KEYBOARD = "keyboard"


KEYBOARD = KeyboardGlyphs.KEYBOARD

GlyphSet = PadFamily | KeyboardGlyphs
