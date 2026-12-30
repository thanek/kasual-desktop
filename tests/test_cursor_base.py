from unittest.mock import MagicMock

import pytest

from domain.menu.cursor_base import Cursor
from domain.shared.feedback import Cue
from kasual_kit.navigation import Event


class MotionlessCursor(Cursor):
    def _destination(self, event):
        return None


@pytest.fixture
def cursor():
    return MotionlessCursor(count=lambda: 5, render=MagicMock(), on_activate=MagicMock(),
                            on_dismiss=MagicMock(), feedback=MagicMock())


def test_starts_at_the_first_item(cursor):
    assert cursor.index == 0


def test_reset_selects_and_renders(cursor):
    cursor.reset(4)
    assert cursor.index == 4
    cursor._render.assert_called_once_with(4)


def test_select_activates_the_current_item(cursor):
    cursor.reset(2)
    cursor.handle_pad(Event.SELECT)
    cursor._on_activate.assert_called_once_with(2)


@pytest.mark.parametrize("event", [Event.CANCEL, Event.ACTIONS])
def test_cancel_and_actions_dismiss(cursor, event):
    cursor.handle_pad(event)
    cursor._on_dismiss.assert_called_once_with()


def test_hovering_another_item_selects_it_audibly(cursor):
    cursor.hover(4)
    assert cursor.index == 4
    cursor._render.assert_called_once_with(4)
    cursor._feedback.play.assert_called_once_with(Cue.CURSOR)


def test_hovering_the_current_item_changes_nothing(cursor):
    cursor.hover(0)
    cursor._render.assert_not_called()
    cursor._feedback.play.assert_not_called()
