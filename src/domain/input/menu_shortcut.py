from typing import Protocol

from domain.input.recall_buttons import DIRECTIONS, RecallButton, in_order
from domain.input.vocabulary import Shortcut
from kasual_kit.hints import Button, Direction
from kasual_kit.menu_shortcut import MenuShortcut, ShortcutPart


class MenuShortcutView(Protocol):
    def show_menu_shortcut(self, shortcut: MenuShortcut) -> None: ...


def menu_shortcut_of(shortcut: Shortcut) -> MenuShortcut:
    return MenuShortcut(tuple(map(_part, in_order(shortcut.buttons))), shortcut.is_hold)


def _part(button: RecallButton) -> ShortcutPart:
    name = button.value.lower()
    return Direction(name) if button in DIRECTIONS else Button(name)
