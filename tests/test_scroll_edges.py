"""Tests for scrolled lists blurring and fading out under the edges of their card."""

import pytest
from PyQt6.QtWidgets import QLabel, QWidget

from infrastructure.common.qt.overlays.app_list import list_scroll
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.theme import LIQUID_GLASS_THEME, SIMPLE_THEME

_ROWS = 30
_ROW_PX = 48
_WINDOW_PX = 400
_NEARLY_GONE = 8


@pytest.fixture
def wear():
    def wear_theme(theme):
        styles.use(theme)
    yield wear_theme
    styles.use(SIMPLE_THEME)


def scrolled_list(qapp):
    window = QWidget()
    window.resize(_WINDOW_PX, _WINDOW_PX)
    scroll, rows = list_scroll()
    scroll.setParent(window)
    scroll.setGeometry(0, 0, _WINDOW_PX, _WINDOW_PX)
    for number in range(_ROWS):
        row = QLabel(str(number))
        row.setFixedHeight(_ROW_PX)
        row.setStyleSheet("background: white;")
        rows.addWidget(row)
    window.show()
    qapp.processEvents()
    return window, scroll


def edges(scroll):
    image = scroll.grab().toImage()
    middle = scroll.viewport().width() // 2
    return tuple("faded" if alpha < _NEARLY_GONE else "whole" if alpha == 255 else alpha
                 for alpha in (image.pixelColor(middle, 0).alpha(),
                               image.pixelColor(middle, scroll.viewport().height() - 1).alpha()))


def scroll_to(qapp, scroll, share):
    bar = scroll.verticalScrollBar()
    bar.setValue(round(bar.maximum() * share))
    qapp.processEvents()


def test_the_simple_theme_cuts_lists_off_sharply(qapp, wear):
    wear(SIMPLE_THEME)
    _window, scroll = scrolled_list(qapp)
    assert scroll.viewport().graphicsEffect() is None


def test_only_the_edge_with_more_to_scroll_fades(qapp, wear):
    wear(LIQUID_GLASS_THEME)
    _window, scroll = scrolled_list(qapp)
    assert edges(scroll) == ("whole", "faded")


def test_both_edges_fade_in_the_middle_of_the_list(qapp, wear):
    wear(LIQUID_GLASS_THEME)
    _window, scroll = scrolled_list(qapp)
    scroll_to(qapp, scroll, 0.5)
    assert edges(scroll) == ("faded", "faded")


def test_the_end_of_the_list_shows_its_last_row_whole(qapp, wear):
    wear(LIQUID_GLASS_THEME)
    _window, scroll = scrolled_list(qapp)
    scroll_to(qapp, scroll, 1.0)
    assert edges(scroll) == ("faded", "whole")
