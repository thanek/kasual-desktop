#!/usr/bin/env python3
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

from kasual_kit.glyphs import FACE_BUTTONS, SHOULDER_BUTTONS
from kasual_kit.hint_bar_geometry import BAR_HEIGHT, CARD_WIDTH, GLYPH_SIZE
from kasual_kit.palette import CHROME_BG, HINT_TEXT, SURFACE_HI

QT_ALPHA = re.compile(r"rgba\((\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)")
QT_FULL_ALPHA = 255


def css_colour(qt_colour: str) -> str:
    match = QT_ALPHA.fullmatch(qt_colour)
    if match is None:
        return qt_colour
    red, green, blue, alpha = (int(part) for part in match.groups())
    return f"rgba({red}, {green}, {blue}, {round(alpha / QT_FULL_ALPHA, 3)})"


def kit() -> dict:
    return {
        "palette": {
            "chromeBackground": css_colour(CHROME_BG),
            "surfaceHigh": css_colour(SURFACE_HI),
            "hintText": css_colour(HINT_TEXT),
        },
        "hintBar": {"width": CARD_WIDTH, "height": BAR_HEIGHT, "glyphSize": GLYPH_SIZE},
        "faceButtons": {
            family.value: {button.name: list(face) for button, face in faces.items()}
            for family, faces in FACE_BUTTONS.items()
        },
        "shoulderButtons": {
            family.value: {button.name: text for button, text in shoulders.items()}
            for family, shoulders in SHOULDER_BUTTONS.items()
        },
    }


def kit_script() -> str:
    return f"KasualPad.Kit = Object.freeze({json.dumps(kit(), ensure_ascii=False, indent=2)});\n"


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(kit_script(), encoding="utf-8")
