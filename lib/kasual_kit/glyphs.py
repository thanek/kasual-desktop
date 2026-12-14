"""How each family of pads prints its buttons, and which key stands in for each, which every hint bar draws by position."""

from __future__ import annotations

from PyQt6.QtGui import QKeySequence

from kasual_kit.glyph_set import KEYBOARD, GlyphSet
from kasual_kit.hints import Button
from kasual_kit.keyboard import KEY_EVENTS
from kasual_kit.pad_controls import PadButton, PadFamily
from kasual_kit.pad_interpreter import BUTTON_EVENTS

FACE_BUTTONS: dict[PadFamily, dict[Button, tuple[str, str | None, str]]] = {
    PadFamily.XBOX: {
        Button.A: ("A", "#3a9b35", "white"),
        Button.B: ("B", "#cc3a3a", "white"),
        Button.X: ("X", "#2f6fd1", "white"),
        Button.Y: ("Y", "#e0b00f", "black"),
    },
    PadFamily.PLAYSTATION: {
        Button.A: ("✕", None, "#8fb4f0"),
        Button.B: ("○", None, "#f07a7a"),
        Button.X: ("□", None, "#f09ad0"),
        Button.Y: ("△", None, "#6fd3ae"),
    },
    PadFamily.NINTENDO: {
        Button.A: ("B", None, "white"),
        Button.B: ("A", None, "white"),
        Button.X: ("Y", None, "white"),
        Button.Y: ("X", None, "white"),
    },
}

SHOULDER_BUTTONS: dict[PadFamily, dict[Button, str]] = {
    PadFamily.XBOX:        {Button.LB: "LB", Button.RB: "RB", Button.LT: "LT", Button.RT: "RT"},
    PadFamily.PLAYSTATION: {Button.LB: "L1", Button.RB: "R1", Button.LT: "L2", Button.RT: "R2"},
    PadFamily.NINTENDO:    {Button.LB: "L",  Button.RB: "R",  Button.LT: "ZL", Button.RT: "ZR"},
}


_PAD_BUTTON_AT: dict[Button, PadButton] = {
    Button.A:  PadButton.SOUTH,
    Button.B:  PadButton.EAST,
    Button.X:  PadButton.WEST,
    Button.Y:  PadButton.NORTH,
    Button.LB: PadButton.TL,
    Button.RB: PadButton.TR,
    Button.LT: PadButton.TL2,
    Button.RT: PadButton.TR2,
}


def keyboard_key(button: Button) -> str | None:
    event = BUTTON_EVENTS.get(_PAD_BUTTON_AT.get(button))
    key = next((key for key, stands_for in KEY_EVENTS.items() if stands_for is event), None)
    return None if key is None else QKeySequence(key).toString(QKeySequence.SequenceFormat.NativeText)


def key_as_written(portable_name: str) -> str:
    return QKeySequence(portable_name).toString(QKeySequence.SequenceFormat.NativeText) or portable_name


def glyph_text(button: Button, family: GlyphSet) -> str:
    if family is KEYBOARD:
        return keyboard_key(button) or ""
    if button in FACE_BUTTONS[family]:
        return FACE_BUTTONS[family][button][0]
    return SHOULDER_BUTTONS[family].get(button, "")
