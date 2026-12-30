"""The name of the open file at the top of the screen."""

import pytest
from PyQt6.QtGui import QImage, QPainter

import screen_title
from screen_title import ScreenTitle


@pytest.fixture
def title(qapp, monkeypatch):
    monkeypatch.setattr(screen_title, "_SHOWN_FOR_MS", 50)
    return ScreenTitle()


def _is_painted(title: ScreenTitle) -> bool:
    screen = QImage(800, 200, QImage.Format.Format_ARGB32_Premultiplied)
    screen.fill(0)
    blank = screen.copy()
    painter = QPainter(screen)
    title.paint(painter, screen.width())
    painter.end()
    return screen != blank


def test_nothing_is_painted_before_a_title_is_shown(title):
    assert not _is_painted(title)


def test_a_title_disappears_after_a_moment(title, qtbot):
    title.show("Film.mp4")
    assert _is_painted(title)
    with qtbot.waitSignal(title.changed, timeout=2000):
        pass
    assert not _is_painted(title)


def test_a_title_that_disappeared_can_be_shown_again(title, qtbot):
    title.show("Film.mp4")
    with qtbot.waitSignal(title.changed, timeout=2000):
        pass
    title.show_again()
    assert _is_painted(title)


def test_an_empty_title_leaves_no_box(title):
    title.show("")
    assert not _is_painted(title)
