"""Tests for reporting a window's frosted panes to the compositor."""

import pytest
from PyQt6.QtCore import QRect
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui import glass


class RecordingBackdrop:
    def __init__(self):
        self.prepared = []
        self.frosted = []

    def prepare(self, window):
        self.prepared.append(window)

    def frost(self, window, panes):
        self.frosted.append(panes)


@pytest.fixture
def backdrop():
    recording = RecordingBackdrop()
    glass.use(recording)
    yield recording
    glass.use(glass.NoBackdrop())


@pytest.fixture
def window(qtbot):
    widget = QWidget()
    widget.resize(400, 300)
    card = QWidget(widget)
    card.setGeometry(50, 40, 200, 100)
    qtbot.addWidget(widget)
    return widget, card


def frost_the_card(window, card):
    return glass.frost(window, lambda: [glass.pane_over(card, window, 24)], watched=[card])


def test_reports_the_pane_where_it_sits_in_its_window(qtbot, backdrop, window):
    widget, card = window
    frost_the_card(widget, card)
    widget.show()
    qtbot.waitUntil(lambda: bool(backdrop.frosted))
    assert backdrop.frosted[-1] == (glass.Pane(QRect(50, 40, 200, 100), 24),)


def test_follows_the_pane_as_it_moves(qtbot, backdrop, window):
    widget, card = window
    frost_the_card(widget, card)
    widget.show()
    qtbot.waitUntil(lambda: bool(backdrop.frosted))
    card.move(60, 40)
    qtbot.waitUntil(lambda: backdrop.frosted[-1][0].rect.x() == 60)


def test_a_hidden_pane_is_no_longer_frosted(qtbot, backdrop, window):
    widget, card = window
    frost_the_card(widget, card)
    widget.show()
    qtbot.waitUntil(lambda: bool(backdrop.frosted))
    card.hide()
    qtbot.waitUntil(lambda: backdrop.frosted[-1] == ())


def test_says_nothing_while_the_panes_stay_put(qtbot, backdrop, window):
    widget, card = window
    frosted = frost_the_card(widget, card)
    widget.show()
    qtbot.waitUntil(lambda: bool(backdrop.frosted))
    reports = len(backdrop.frosted)
    frosted.refresh()
    qtbot.wait(20)
    assert len(backdrop.frosted) == reports


def test_prepares_the_window_before_it_shows(backdrop, window):
    widget, card = window
    frost_the_card(widget, card)
    assert backdrop.prepared == [widget]


def test_without_a_backdrop_nothing_is_frosted(window):
    widget, card = window
    assert frost_the_card(widget, card) is None
