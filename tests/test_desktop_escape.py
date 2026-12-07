"""What Escape means on the Desktop: the Home menu from the tiles, otherwise the pad's B."""

from types import SimpleNamespace
from unittest.mock import MagicMock

from infrastructure.common.qt.desktop.desktop import Desktop
from kasual_kit.navigation import Event


def _desktop(*, in_tiles=True, overlay_on_top=False):
    handle_pad = object()
    top = object() if overlay_on_top else handle_pad
    return SimpleNamespace(
        _nav=SimpleNamespace(in_tiles=in_tiles),
        _gamepad=MagicMock(**{"top_handler.return_value": top}),
        _handle_pad=handle_pad,
    )


class TestEscapeMeaning:
    def test_on_the_tiles_it_opens_the_home_menu(self):
        assert Desktop.escape_meaning(_desktop()) is Event.ESCAPE_HOME

    def test_with_an_overlay_open_it_closes_the_overlay(self):
        assert Desktop.escape_meaning(_desktop(overlay_on_top=True)) is Event.CANCEL

    def test_on_the_top_bar_it_returns_to_the_tiles(self):
        assert Desktop.escape_meaning(_desktop(in_tiles=False)) is Event.CANCEL
