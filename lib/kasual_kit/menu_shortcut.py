from __future__ import annotations

import json
from dataclasses import dataclass

from kasual_kit.hints import Button, Direction

ShortcutPart = Button | Direction


@dataclass(frozen=True)
class MenuShortcut:
    parts: tuple[ShortcutPart, ...]
    is_hold: bool = False

    def to_json(self) -> str:
        return json.dumps({"parts": self.parts, "is_hold": self.is_hold})

    @staticmethod
    def from_json(text: str) -> MenuShortcut:
        fields = json.loads(text)
        return MenuShortcut(tuple(map(_part, fields["parts"])), bool(fields["is_hold"]))


PRESS_OF_HOME = MenuShortcut((Button.HOME,))


def _part(name: str) -> ShortcutPart:
    return Direction(name) if name in set(Direction) else Button(name)
