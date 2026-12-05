"""Scrolling a pad-driven list with the right stick: the page moves and the cursor keeps to a row in sight."""

import pytest
from PyQt6.QtWidgets import QFrame, QScrollArea, QVBoxLayout, QWidget

from infrastructure.common.qt.ui.stick_scroll import scroll_with_stick
from kasual_kit.navigation import Event

ROW_HEIGHT = 50
MARGIN = 58


@pytest.fixture
def page(qtbot):
    content = QWidget()
    layout = QVBoxLayout(content)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    rows = []
    for _ in range(30):
        row = QFrame()
        row.setFixedHeight(ROW_HEIGHT)
        layout.addWidget(row)
        rows.append(row)
    area = QScrollArea()
    area.setWidget(content)
    area.setWidgetResizable(True)
    area.resize(400, 600)
    qtbot.addWidget(area)
    area.show()
    return area, rows


def _in_sight(area, row):
    top = row.mapTo(area.widget(), row.rect().topLeft()).y()
    value = area.verticalScrollBar().value()
    return top >= value and top + row.height() <= value + area.viewport().height()


class TestStickScroll:
    def test_moves_the_page_by_a_third_of_what_is_seen(self, page):
        area, rows = page
        scroll_with_stick(area, Event.SCROLL_DOWN, rows, 0, MARGIN)
        assert area.verticalScrollBar().value() == area.viewport().height() // 3

    def test_keeps_the_cursor_while_its_row_is_still_in_sight(self, page):
        area, rows = page
        assert scroll_with_stick(area, Event.SCROLL_DOWN, rows, 5, MARGIN) == 5

    def test_brings_the_cursor_along_once_its_row_leaves_sight(self, page):
        area, rows = page
        focused = 0
        for _ in range(4):
            focused = scroll_with_stick(area, Event.SCROLL_DOWN, rows, focused, MARGIN)
        assert focused > 0
        assert _in_sight(area, rows[focused])

    def test_scrolling_back_up_brings_the_cursor_back_too(self, page):
        area, rows = page
        area.verticalScrollBar().setValue(area.verticalScrollBar().maximum())
        focused = scroll_with_stick(area, Event.SCROLL_UP, rows, 29, MARGIN)
        for _ in range(20):
            focused = scroll_with_stick(area, Event.SCROLL_UP, rows, focused, MARGIN)
        assert area.verticalScrollBar().value() == 0
        assert _in_sight(area, rows[focused])

    def test_skips_rows_the_cursor_cannot_stand_on(self, page):
        area, rows = page
        focused = 0
        for _ in range(4):
            focused = scroll_with_stick(area, Event.SCROLL_DOWN, rows, focused, MARGIN,
                                        can_focus=lambda index: index % 2 == 0)
        assert focused % 2 == 0
