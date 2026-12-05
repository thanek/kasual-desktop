#!/usr/bin/env python3
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

from kasual_kit.hint_bar_geometry import BAR_HEIGHT


def kit() -> dict:
    return {"hintBar": {"height": BAR_HEIGHT}}


def kit_script() -> str:
    return f"KasualPad.Kit = Object.freeze({json.dumps(kit(), ensure_ascii=False, indent=2)});\n"


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(kit_script(), encoding="utf-8")
