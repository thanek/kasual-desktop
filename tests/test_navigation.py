"""Tests for FocusNavigator — the tile-bar / top-bar focus state machine.

Pure interaction logic over a mocked tilebar/topbar pair and a mock Feedback
port; no Qt. Events are passed as plain strings (StrEnum-compatible).
"""

from unittest.mock import MagicMock

from domain.navigation import hints
from domain.navigation.focus_navigator import FocusNavigator


def _make(topbar_count=3, hint_bar=None, on_topbar_menu=None):
    tilebar = MagicMock()
    tilebar.move.return_value = True
    tilebar.current_is_add.return_value = False   # the [＋] tile is not focused
    topbar = MagicMock()
    topbar.count = topbar_count
    topbar.default_index = 0   # entry lands here (real bars point this at Power)
    topbar.has_menu_at.return_value = False   # no Power split-button by default
    on_tile_menu = MagicMock()
    feedback = MagicMock()
    gamepad = MagicMock()
    nav = FocusNavigator(
        tilebar, topbar, on_tile_menu=on_tile_menu, feedback=feedback,
        gamepad=gamepad, hint_bar=hint_bar, on_topbar_menu=on_topbar_menu,
    )
    return nav, tilebar, topbar, on_tile_menu, gamepad


class TestBasics:
    def test_starts_in_tiles(self):
        nav, *_ = _make()
        assert nav.in_tiles is True


class TestPadInTiles:
    def test_left_moves_tilebar(self):
        nav, tilebar, *_ = _make()
        nav.handle_pad("left")
        tilebar.move.assert_called_once_with(-1)

    def test_right_moves_tilebar(self):
        nav, tilebar, *_ = _make()
        nav.handle_pad("right")
        tilebar.move.assert_called_once_with(+1)

    def test_select_activates_current_tile(self):
        nav, tilebar, *_ = _make()
        nav.handle_pad("select")
        tilebar.select_current.assert_called_once()

    def test_actions_opens_tile_menu(self):
        nav, _, _, on_tile_menu, *_ = _make()
        nav.handle_pad("actions")
        on_tile_menu.assert_called_once()

    def test_up_switches_to_topbar(self):
        nav, *_ = _make(topbar_count=3)
        nav.handle_pad("up")
        assert nav.in_tiles is False

    def test_up_lands_on_default_index(self):
        # Entry focuses the bar's default button (Power), not the left-most one.
        nav, _, topbar, *_ = _make(topbar_count=3)
        topbar.default_index = 2
        nav.handle_pad("up")
        nav.handle_pad("select")
        topbar.trigger.assert_called_once_with(2)

    def test_up_ignored_when_no_topbar_buttons(self):
        nav, *_ = _make(topbar_count=0)
        nav.handle_pad("up")
        assert nav.in_tiles is True

    def test_section_prev_switches_to_topbar(self):
        # LB jumps to the top bar, mirroring the Home Overlay's SECTION_PREV.
        nav, *_ = _make(topbar_count=3)
        nav.handle_pad("section_prev")
        assert nav.in_tiles is False

    def test_section_prev_ignored_when_no_topbar_buttons(self):
        nav, *_ = _make(topbar_count=0)
        nav.handle_pad("section_prev")
        assert nav.in_tiles is True


class TestPadInTopbar:
    def _in_topbar(self, topbar_count=3):
        nav, tilebar, topbar, *_ = _make(topbar_count)
        nav.handle_pad("up")          # enter topbar at index 0
        return nav, tilebar, topbar

    def test_right_increments_index_modulo(self):
        nav, _, topbar = self._in_topbar(topbar_count=3)
        nav.handle_pad("right")
        nav.handle_pad("select")
        topbar.trigger.assert_called_once_with(1)

    def test_right_wraps_around(self):
        nav, _, topbar = self._in_topbar(topbar_count=2)
        nav.handle_pad("right")
        nav.handle_pad("right")       # 0 → 1 → 0
        nav.handle_pad("select")
        topbar.trigger.assert_called_once_with(0)

    def test_left_wraps_to_last(self):
        nav, _, topbar = self._in_topbar(topbar_count=3)
        nav.handle_pad("left")        # 0 → 2
        nav.handle_pad("select")
        topbar.trigger.assert_called_once_with(2)

    def test_down_returns_to_tiles(self):
        nav, *_ = self._in_topbar()
        nav.handle_pad("down")
        assert nav.in_tiles is True

    def test_cancel_returns_to_tiles(self):
        nav, *_ = self._in_topbar()
        nav.handle_pad("cancel")
        assert nav.in_tiles is True

    def test_section_next_returns_to_tiles(self):
        # RB drops back to the tiles, mirroring the Home Overlay's SECTION_NEXT.
        nav, *_ = self._in_topbar()
        nav.handle_pad("section_next")
        assert nav.in_tiles is True


class TestRenderAndHover:
    def test_render_tiles_highlights_tilebar(self):
        nav, tilebar, topbar, *_ = _make()
        nav.render()
        tilebar.set_focused.assert_called_with(True)
        topbar.set_selected.assert_called_with(None)

    def test_render_topbar_highlights_button(self):
        nav, tilebar, topbar, *_ = _make()
        nav.handle_pad("up")
        nav.handle_pad("right")       # index 1
        nav.render()
        tilebar.set_focused.assert_called_with(False)
        topbar.set_selected.assert_called_with(1)

    def test_hover_topbar_sets_index(self):
        nav, _, topbar, *_ = _make()
        nav.hover_topbar(2)
        nav.handle_pad("select")
        topbar.trigger.assert_called_once_with(2)

    def test_hover_tiles_returns_to_tiles(self):
        nav, *_ = _make()
        nav.handle_pad("up")
        nav.hover_tiles()
        assert nav.in_tiles is True

    def test_focus_topbar_switches_and_renders(self):
        nav, tilebar, topbar, *_ = _make()
        nav.focus_topbar()
        assert nav.in_tiles is False
        tilebar.set_focused.assert_called_with(False)


class TestHintBar:
    def test_render_shows_tiles_hints(self):
        hint_bar = MagicMock()
        nav, *_ = _make(hint_bar=hint_bar)
        nav.render()
        hint_bar.show_hints.assert_called_with(hints.TILES)

    def test_moving_to_topbar_switches_hints(self):
        hint_bar = MagicMock()
        nav, *_ = _make(hint_bar=hint_bar)
        nav.handle_pad("up")
        hint_bar.show_hints.assert_called_with(hints.TOPBAR)

    def test_power_button_advertises_options_hint(self):
        hint_bar = MagicMock()
        nav, _, topbar, *_ = _make(hint_bar=hint_bar)
        topbar.has_menu_at.return_value = True   # focused button is the Power split-button
        nav.handle_pad("up")
        hint_bar.show_hints.assert_called_with(hints.TOPBAR_POWER)

    def test_close_on_topbar_opens_menu(self):
        on_topbar_menu = MagicMock()
        nav, _, topbar, *_ = _make(on_topbar_menu=on_topbar_menu)
        nav.handle_pad("up")            # into the top bar (index 0)
        nav.handle_pad("right")         # focus index 1
        nav.handle_pad("actions")       # Y → open the focused button's dropdown
        on_topbar_menu.assert_called_once_with(1)

    def test_actions_on_tiles_does_not_open_topbar_menu(self):
        on_topbar_menu = MagicMock()
        nav, *_ = _make(on_topbar_menu=on_topbar_menu)
        nav.handle_pad("actions")       # in tiles → the tile popover, not this
        on_topbar_menu.assert_not_called()

    def test_returning_to_tiles_switches_hints_back(self):
        hint_bar = MagicMock()
        nav, *_ = _make(hint_bar=hint_bar)
        nav.handle_pad("up")
        nav.handle_pad("down")
        hint_bar.show_hints.assert_called_with(hints.TILES)

    def test_hover_tiles_syncs_hints(self):
        hint_bar = MagicMock()
        nav, *_ = _make(hint_bar=hint_bar)
        nav.handle_pad("up")          # into topbar
        hint_bar.reset_mock()
        nav.hover_tiles()
        hint_bar.show_hints.assert_called_once_with(hints.TILES)

    def test_add_tile_shows_its_own_hints_without_actions(self):
        hint_bar = MagicMock()
        nav, tilebar, *_ = _make(hint_bar=hint_bar)
        tilebar.current_is_add.return_value = True   # focus landed on the [＋]
        nav.handle_pad("right")
        hint_bar.show_hints.assert_called_with(hints.TILES_ADD)

    def test_moving_off_add_tile_restores_tiles_hints(self):
        hint_bar = MagicMock()
        nav, tilebar, *_ = _make(hint_bar=hint_bar)
        tilebar.current_is_add.return_value = True
        nav.handle_pad("right")
        hint_bar.show_hints.assert_called_with(hints.TILES_ADD)
        tilebar.current_is_add.return_value = False   # moved back onto an app tile
        nav.handle_pad("left")
        hint_bar.show_hints.assert_called_with(hints.TILES)

    def test_no_hint_bar_is_a_noop(self):
        nav, *_ = _make(hint_bar=None)
        nav.render()                  # must not raise


class TestEscapeHome:
    def test_escape_home_triggers_gamepad_when_in_tiles(self):
        nav, _, _, _, gamepad = _make()
        nav.handle_pad("escape_home")
        gamepad.trigger_home.assert_called_once()

    def test_escape_home_ignored_when_in_topbar(self):
        nav, _, _, _, gamepad = _make()
        nav.handle_pad("up")          # enter topbar
        nav.handle_pad("escape_home")
        gamepad.trigger_home.assert_not_called()

    def test_escape_home_noop_without_gamepad(self):
        nav = FocusNavigator(
            MagicMock(), MagicMock(),
            on_tile_menu=MagicMock(), feedback=MagicMock(),
            gamepad=None,
        )
        nav.handle_pad("escape_home")  # should not raise
