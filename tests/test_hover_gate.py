"""Only a mouse that really moves within one window lets hovers through again; a pointer at rest seen through another surface does not."""

import pytest
from PyQt6.QtWidgets import QWidget

from infrastructure.common.qt.ui.hover import ParkedCursorGate
from tests.pointer import pointer_at


@pytest.fixture
def desktop(qapp):
    window = QWidget()
    window.resize(400, 300)
    window.show()
    yield window
    window.close()


@pytest.fixture
def overlay(qapp):
    window = QWidget()
    window.resize(400, 300)
    window.show()
    yield window
    window.close()


@pytest.fixture
def gate(desktop, overlay):
    pointer_at(desktop, 100, 100)
    gate = ParkedCursorGate()
    gate.block_until_moved()
    return gate


def test_lets_everything_through_until_blocked(qapp):
    assert ParkedCursorGate().lets_through()


def test_a_parked_mouse_lets_nothing_through(gate, desktop):
    pointer_at(desktop, 100, 100)
    pointer_at(desktop, 100, 100)
    assert not gate.lets_through()


def test_a_mouse_moving_within_a_window_opens_it(gate, desktop):
    pointer_at(desktop, 100, 100)
    pointer_at(desktop, 140, 100)
    assert gate.lets_through()


def test_stays_open_once_the_mouse_moved(gate, desktop):
    pointer_at(desktop, 100, 100)
    pointer_at(desktop, 140, 100)
    gate.lets_through()
    assert gate.lets_through()


def test_a_parked_mouse_seen_through_another_window_is_no_move(gate, desktop, overlay):
    pointer_at(desktop, 100, 100)
    pointer_at(overlay, 300, 250)
    pointer_at(desktop, 100, 100)
    assert not gate.lets_through()


def test_a_move_before_the_block_does_not_count(desktop, overlay):
    gate = ParkedCursorGate()
    pointer_at(desktop, 100, 100)
    pointer_at(desktop, 140, 100)
    gate.block_until_moved()
    pointer_at(desktop, 140, 100)
    assert not gate.lets_through()


def test_parking_here_blocks_too(gate, desktop):
    pointer_at(desktop, 100, 100)
    pointer_at(desktop, 140, 100)
    gate.park_here()
    assert not gate.lets_through()
