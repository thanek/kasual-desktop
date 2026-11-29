"""How each family of pads prints its buttons, which every hint bar draws by position."""

from __future__ import annotations

from kasual_kit.hints import Button
from kasual_kit.pad_controls import PadFamily
from kasual_kit.palette import SURFACE_HI

FACE_BUTTONS: dict[PadFamily, dict[Button, tuple[str, str, str]]] = {
    PadFamily.XBOX: {
        Button.A: ("A", "#3a9b35", "white"),
        Button.B: ("B", "#cc3a3a", "white"),
        Button.X: ("X", "#2f6fd1", "white"),
        Button.Y: ("Y", "#e0b00f", "black"),
    },
    PadFamily.PLAYSTATION: {
        Button.A: ("✕", SURFACE_HI, "#8fb4f0"),
        Button.B: ("○", SURFACE_HI, "#f07a7a"),
        Button.X: ("□", SURFACE_HI, "#f09ad0"),
        Button.Y: ("△", SURFACE_HI, "#6fd3ae"),
    },
    PadFamily.NINTENDO: {
        Button.A: ("B", SURFACE_HI, "white"),
        Button.B: ("A", SURFACE_HI, "white"),
        Button.X: ("Y", SURFACE_HI, "white"),
        Button.Y: ("X", SURFACE_HI, "white"),
    },
}

SHOULDER_BUTTONS: dict[PadFamily, dict[Button, str]] = {
    PadFamily.XBOX:        {Button.LB: "LB", Button.RB: "RB", Button.LT: "LT", Button.RT: "RT"},
    PadFamily.PLAYSTATION: {Button.LB: "L1", Button.RB: "R1", Button.LT: "L2", Button.RT: "R2"},
    PadFamily.NINTENDO:    {Button.LB: "L",  Button.RB: "R",  Button.LT: "ZL", Button.RT: "ZR"},
}


def glyph_text(button: Button, family: PadFamily) -> str:
    if button in FACE_BUTTONS[family]:
        return FACE_BUTTONS[family][button][0]
    return SHOULDER_BUTTONS[family].get(button, "")
