import pytest
from PyQt6.QtCore import QPoint

from infrastructure.common.qt import pointer_idleness
from infrastructure.windows.input.pointer_hiding import WindowsPointerHiding

TICKS_UNTIL_IT_RESTS = 10


class RecordingPointer:
    def __init__(self):
        self.visible = True

    def show(self, visible):
        self.visible = visible
        return True


class Mouse:
    def __init__(self):
        self.position = QPoint(10, 10)

    def pos(self):
        return self.position


@pytest.fixture
def mouse(monkeypatch):
    mouse = Mouse()
    monkeypatch.setattr(pointer_idleness, "QCursor", mouse)
    return mouse


@pytest.fixture
def pointer():
    return RecordingPointer()


@pytest.fixture
def hiding(qapp, mouse, pointer):
    hiding = WindowsPointerHiding(pointer=pointer)
    yield hiding
    hiding.keep_visible()


def _rest(hiding, ticks=TICKS_UNTIL_IT_RESTS):
    for _ in range(ticks):
        hiding._idleness._tick()


def test_a_resting_pointer_hides(hiding, pointer):
    hiding.hide_while_idle()
    _rest(hiding, TICKS_UNTIL_IT_RESTS - 1)
    assert pointer.visible
    _rest(hiding, 1)
    assert not pointer.visible


def test_moving_the_mouse_brings_it_back(hiding, pointer, mouse):
    hiding.hide_while_idle()
    _rest(hiding)
    mouse.position = QPoint(11, 10)
    _rest(hiding, 1)
    assert pointer.visible


def test_it_comes_back_when_the_gamepad_leaves(hiding, pointer):
    hiding.hide_while_idle()
    _rest(hiding)
    hiding.keep_visible()
    assert pointer.visible
    assert not hiding._idleness._timer.isActive()


def test_it_rests_anew_after_the_gamepad_returns(hiding, pointer):
    hiding.hide_while_idle()
    _rest(hiding)
    hiding.keep_visible()
    hiding.hide_while_idle()
    assert pointer.visible
    _rest(hiding)
    assert not pointer.visible
