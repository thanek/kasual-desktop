from unittest.mock import MagicMock

from domain.catalog.app import App
from domain.provisioning.add_apps import AppOffer
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.game_library import GameShelf
from domain.provisioning.recommended_apps import RECOMMENDED
from infrastructure.common.qt.overlays.add_app_overlay import AddAppOverlay
from kasual_kit.navigation import Event


def _candidate(key):
    return CandidateApp(key, App(name=key.title(), command=key, icon="fa5s.folder-open"),
                        order=0, default_selected=False)


STEAM, FILES, GIMP, ZED = (_candidate(k) for k in ("steam", "files", "gimp", "zed"))


class FakeShelf:
    def __init__(self, *pinned):
        self.pinned = set(pinned)
        self.flips = []

    def is_on(self, candidate):
        return candidate.key in self.pinned

    def flip(self, candidate):
        self.flips.append(candidate.key)
        self.pinned ^= {candidate.key}


def _overlay(mock_gamepad, shelf=None, offer=None, closed=None):
    shelf = shelf or FakeShelf()
    overlay = AddAppOverlay(
        mock_gamepad, MagicMock(), offer or AppOffer([GameShelf(RECOMMENDED, [STEAM, FILES])], [GIMP, ZED]),
        is_on=shelf.is_on, flip=shelf.flip,
        on_close=lambda: (closed if closed is not None else []).append(1),
    )
    return overlay, shelf


def _captions(overlay):
    from PyQt6.QtWidgets import QLabel
    return [label.text() for label in overlay._scroll.widget().findChildren(QLabel)]


class TestShowing:
    def test_recommended_apps_come_first_then_the_others(self, mock_gamepad):
        overlay, _ = _overlay(mock_gamepad)
        assert [row.text().strip() for row in overlay._rows] == ["Steam", "Files", "Gimp", "Zed"]
        assert _captions(overlay) == ["Recommended apps", "Others"]

    def test_the_libraries_come_in_the_order_they_are_offered(self, mock_gamepad):
        offer = AppOffer([GameShelf("Steam", [ZED]), GameShelf(RECOMMENDED, [STEAM])], [GIMP])
        overlay, _ = _overlay(mock_gamepad, offer=offer)
        assert [row.text().strip() for row in overlay._rows] == ["Zed", "Steam", "Gimp"]
        assert _captions(overlay) == ["Steam library", "Recommended apps", "Others"]

    def test_a_group_with_nothing_to_offer_is_left_out(self, mock_gamepad):
        overlay, _ = _overlay(mock_gamepad, offer=AppOffer([], [GIMP]))
        assert _captions(overlay) == ["Others"]
        assert len(overlay._rows) == 1

    def test_apps_already_on_the_desktop_are_switched_on(self, mock_gamepad):
        overlay, _ = _overlay(mock_gamepad, FakeShelf("files", "zed"))
        assert [row.toggle.isChecked() for row in overlay._rows] == [False, True, False, True]

    def test_has_no_confirm_button(self, mock_gamepad):
        from PyQt6.QtWidgets import QPushButton
        overlay, _ = _overlay(mock_gamepad)
        buttons = [b for b in overlay.findChildren(QPushButton) if b not in overlay._rows]
        assert buttons == []


class TestFlipping:
    def test_a_flip_applies_at_once_and_keeps_the_window_open(self, mock_gamepad):
        overlay, shelf = _overlay(mock_gamepad)
        overlay._handle_pad("select")
        assert shelf.flips == ["steam"]
        assert overlay._rows[0].toggle.isChecked() is True
        assert overlay._closed is False

    def test_flipping_a_pinned_app_switches_it_off(self, mock_gamepad):
        overlay, shelf = _overlay(mock_gamepad, FakeShelf("steam"))
        overlay._handle_pad("select")
        assert shelf.pinned == set()
        assert overlay._rows[0].toggle.isChecked() is False

    def test_a_click_flips_the_row(self, mock_gamepad):
        overlay, shelf = _overlay(mock_gamepad)
        overlay._rows[2].click()
        assert shelf.flips == ["gimp"]
        assert overlay._cursor.index == 2

class TestNavigation:
    def test_down_walks_across_both_groups(self, mock_gamepad):
        overlay, _ = _overlay(mock_gamepad)
        for _ in range(3):
            overlay._handle_pad("down")
        assert overlay._cursor.index == 3

    def test_rb_jumps_to_the_others(self, mock_gamepad):
        overlay, _ = _overlay(mock_gamepad)
        overlay._handle_pad("section_next")
        assert overlay._cursor.index == 2

    def test_lb_jumps_back_to_the_recommended(self, mock_gamepad):
        overlay, _ = _overlay(mock_gamepad)
        overlay._handle_pad("section_next")
        overlay._handle_pad("down")
        overlay._handle_pad("section_prev")
        assert overlay._cursor.index == 0

    def test_rb_on_the_last_group_returns_to_its_start(self, mock_gamepad):
        overlay, _ = _overlay(mock_gamepad)
        overlay._handle_pad("section_next")
        overlay._handle_pad("down")
        overlay._handle_pad("section_next")
        assert overlay._cursor.index == 2


class TestClosing:
    def test_b_closes_without_flipping_anything(self, mock_gamepad):
        closed = []
        overlay, shelf = _overlay(mock_gamepad, closed=closed)
        overlay._handle_pad("cancel")
        assert closed == [1]
        assert shelf.flips == []
        assert overlay._handle_pad not in mock_gamepad._stack

    def test_outside_click_closes(self, mock_gamepad):
        closed = []
        overlay, _ = _overlay(mock_gamepad, closed=closed)
        overlay._on_outside_click()
        assert closed == [1]


class TestRightStick:
    def test_scrolls_a_long_list_and_the_cursor_follows(self, mock_gamepad):
        others = [_candidate(f"app{number:02}") for number in range(40)]
        overlay, _ = _overlay(mock_gamepad, offer=AppOffer([GameShelf(RECOMMENDED, [STEAM])], others))
        overlay.show()
        scrollbar = overlay._scroll.verticalScrollBar()
        for _ in range(10):
            overlay._handle_pad(Event.SCROLL_DOWN)
        assert scrollbar.value() > 0
        assert overlay._cursor.index > 0
