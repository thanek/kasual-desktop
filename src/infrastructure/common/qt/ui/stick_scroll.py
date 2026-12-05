"""Scrolling a pad-driven list with the right stick: the page moves and the cursor keeps to a row in sight."""

from collections.abc import Callable, Sequence

from PyQt6.QtCore import QPoint
from PyQt6.QtWidgets import QScrollArea, QWidget

from kasual_kit.navigation import Event

SCROLL_EVENTS = {Event.SCROLL_UP: -1, Event.SCROLL_DOWN: +1}
_STEPS_PER_PAGE = 3


def scroll_with_stick(page: QScrollArea, event: str, rows: Sequence[QWidget], focused: int,
                      margin: int, can_focus: Callable[[int], bool] = lambda _index: True) -> int:
    bar = page.verticalScrollBar()
    step = max(page.viewport().height() // _STEPS_PER_PAGE, 1)
    bar.setValue(bar.value() + SCROLL_EVENTS[event] * step)
    return _row_in_sight(page, rows, focused, margin, can_focus)


def _row_in_sight(page: QScrollArea, rows: Sequence[QWidget], focused: int, margin: int,
                  can_focus: Callable[[int], bool]) -> int:
    top = page.verticalScrollBar().value()
    bottom = top + page.viewport().height()
    content_height = page.widget().height()

    def in_sight(index: int) -> bool:
        row = rows[index]
        row_top = row.mapTo(page.widget(), QPoint(0, 0)).y()
        needed_top = max(row_top - margin, 0)
        needed_bottom = min(row_top + row.height() + margin, content_height)
        return needed_top >= top and needed_bottom <= bottom

    if not rows or in_sight(focused):
        return focused
    seen = [index for index in range(len(rows)) if can_focus(index) and in_sight(index)]
    return min(seen, key=lambda index: abs(index - focused), default=focused)
