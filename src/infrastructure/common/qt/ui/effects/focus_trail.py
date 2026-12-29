"""The path of the focus from button to button, told to the effect they wear."""

from PyQt6 import sip
from PyQt6.QtCore import QPoint
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui import effects
from infrastructure.common.qt.ui.effects.effect import Direction


class FocusTrail:
    def __init__(self) -> None:
        self._focused: QWidget | None = None

    @property
    def focused(self) -> QWidget | None:
        return None if self._focused is None or sip.isdeleted(self._focused) else self._focused

    def start_at(self, button: QWidget) -> None:
        self._focused = button

    def move_to(self, button: QWidget) -> None:
        left, self._focused = self._focused, button
        if left is button or not _on_screen(left):
            return
        towards = direction_between(left, button)
        effects.worn().focus_lost(left, towards)
        effects.worn().focus_gained(button, towards)

    def press(self) -> None:
        if _on_screen(self._focused):
            effects.worn().pressed(self._focused)


def direction_between(origin: QWidget, target: QWidget) -> Direction:
    step = _centre(target) - _centre(origin)
    if abs(step.x()) >= abs(step.y()):
        return Direction.RIGHT if step.x() > 0 else Direction.LEFT
    return Direction.DOWN if step.y() > 0 else Direction.UP


def _centre(button: QWidget) -> QPoint:
    return button.mapToGlobal(button.rect().center())


def _on_screen(button: QWidget | None) -> bool:
    return (button is not None and not sip.isdeleted(button)
            and button.isVisible() and not button.size().isEmpty())
