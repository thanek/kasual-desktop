"""
Testy AppTile — światełko stanu, hover, kolor, tytuł i okładka.
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from PyQt6.QtCore import QEvent, QPoint, QPointF, QSize
from PyQt6.QtGui import QEnterEvent, QIcon, QPixmap

from domain.catalog.app_status import AppStatus
from infrastructure.common.qt.desktop.app_tile import ICON_SIZE, TILE_H, TILE_W, AppTile
from infrastructure.common.qt.desktop.status_light import GLOW
from infrastructure.common.qt.desktop.tile_button import TITLE_GAP
from infrastructure.common.qt.ui import styles


@pytest.fixture
def tile(qapp):
    return AppTile(name="Test", icon_name="fa5s.desktop", color="#2e3440")


def _enter_at(pt: QPoint) -> QEnterEvent:
    p = QPointF(pt)
    return QEnterEvent(QPointF(0, 0), p, p)


class TestStatus:
    def test_an_idle_tile_shows_no_light(self, tile):
        assert tile.status is AppStatus.IDLE
        assert tile._status_light.isHidden()

    @pytest.mark.parametrize("status", [AppStatus.STARTING, AppStatus.RUNNING, AppStatus.CLOSING])
    def test_any_other_status_lights_it(self, tile, status):
        tile.show_status(status)
        assert tile.status is status
        assert not tile._status_light.isHidden()

    def test_the_light_knows_whether_its_tile_is_focused(self, tile):
        tile.set_selected(True)
        assert tile._status_light._tile_focused
        tile.set_selected(False)
        assert not tile._status_light._tile_focused

    def test_the_light_goes_out_once_the_app_is_gone(self, tile):
        tile.show_status(AppStatus.CLOSING)
        tile.show_status(AppStatus.IDLE)
        assert tile._status_light.isHidden()


class TestHoverSuppression:
    """A synthetic enterEvent (window above hidden, cursor stationary) must not
    be reported as a hover — otherwise the tile under the idle pointer steals
    selection when the Home Overlay is dismissed."""

    def test_enter_emits_hover_without_prior_leave(self, tile):
        seen = []
        tile.hovered.connect(lambda: seen.append(True))
        tile.enterEvent(_enter_at(QPoint(50, 50)))
        assert seen == [True]

    def test_enter_emits_hover_when_cursor_moved_since_leave(self, tile):
        seen = []
        tile.hovered.connect(lambda: seen.append(True))
        tile._pos_at_leave = QPoint(10, 10)
        tile.enterEvent(_enter_at(QPoint(50, 50)))   # cursor actually moved
        assert seen == [True]

    def test_enter_suppressed_when_cursor_unchanged_since_leave(self, tile):
        seen = []
        tile.hovered.connect(lambda: seen.append(True))
        tile._pos_at_leave = QPoint(50, 50)
        tile.enterEvent(_enter_at(QPoint(50, 50)))   # synthetic: same position
        assert seen == []

    def test_suppression_is_one_shot(self, tile):
        seen = []
        tile.hovered.connect(lambda: seen.append(True))
        tile._pos_at_leave = QPoint(50, 50)
        tile.enterEvent(_enter_at(QPoint(50, 50)))   # suppressed, clears state
        tile.enterEvent(_enter_at(QPoint(50, 50)))   # no stale leave → real hover
        assert seen == [True]

    def test_leave_records_cursor_position(self, tile):
        tile.leaveEvent(QEvent(QEvent.Type.Leave))
        assert isinstance(tile._pos_at_leave, QPoint)


class TestSetColor:
    def test_recolours_button(self, tile):
        tile.set_color("#ff0000")
        assert "#ff0000" in tile._btn.styleSheet()


class TestMarquee:
    @pytest.fixture
    def long_tile(self, qapp):
        return AppTile(name="Long", icon_name="fa5s.desktop", color="#2e3440",
                       full_name="A title far too long to fit on one tile without scrolling")

    def test_scrolling_title_stands_in_for_the_button_text(self, long_tile):
        long_tile.set_selected(True)
        long_tile._start_marquee()
        assert not long_tile._marquee_clip.isHidden()
        assert long_tile._btn.text().strip() == ""

    def test_deselecting_brings_the_button_text_back(self, long_tile):
        long_tile.set_selected(True)
        long_tile._start_marquee()
        long_tile.set_selected(False)
        assert long_tile._marquee_clip.isHidden()
        assert long_tile._btn.text() == "Long"


def _header_artwork(tmp_path, width=460, height=215) -> str:
    from PyQt6.QtGui import QImage
    path = tmp_path / "header.jpg"
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(0x336699)
    image.save(str(path))
    return str(path)


class TestArtwork:
    def test_a_file_named_as_the_icon_is_loaded_from_disk(self, qapp, tmp_path):
        from domain.catalog.app import App
        from infrastructure.common.qt.icons import resolve_app_icon
        app = App(name="Game", command="steam", icon_theme=_header_artwork(tmp_path))
        assert resolve_app_icon(app).actualSize(QSize(1024, 1024)) == QSize(460, 215)

    def test_a_missing_artwork_file_falls_back_to_the_glyph(self, qapp, tmp_path):
        from domain.catalog.app import App
        from infrastructure.common.qt.icons import resolve_app_icon
        app = App(name="Game", command="steam", icon="fa5b.steam", icon_theme=str(tmp_path / "gone.jpg"))
        assert not resolve_app_icon(app).isNull()

    def test_wide_artwork_spans_the_whole_tile_width_keeping_its_proportions(self, qapp, tmp_path):
        from infrastructure.common.qt.ui import styles
        tile = AppTile(name="Game", icon_name="fa5b.steam", color="#1b2838",
                       qicon=QIcon(QPixmap(_header_artwork(tmp_path))))
        frame_width = TILE_W - 2 * styles.tile_rim_px()
        assert tile._btn.has_artwork
        assert tile._btn.artwork_height(TILE_W) == round(frame_width * 215 / 460)

    def test_the_title_is_centred_below_a_header(self, qapp, tmp_path):
        tile = AppTile(name="Game", icon_name="fa5b.steam", color="#1b2838",
                       qicon=QIcon(QPixmap(_header_artwork(tmp_path))))
        button, banner = QSize(TILE_W, TILE_H), tile._btn.artwork_height(TILE_W)
        title_top = tile._btn.title_top(button, ICON_SIZE, 20)
        assert abs((title_top - banner) - (TILE_H - (title_top + 20))) <= 1

    def test_the_icon_and_title_are_centred_together(self, tile):
        title_top = tile._btn.title_top(QSize(TILE_W, TILE_H), ICON_SIZE, 20)
        block_top = title_top - TITLE_GAP - ICON_SIZE
        assert abs(block_top - (TILE_H - (title_top + 20))) <= 1

    def test_every_tile_is_two_by_three(self, tile):
        assert tile._btn.size() == QSize(TILE_W, TILE_W * 3 // 2)

    def test_a_cover_fills_a_tile_as_big_as_any_other(self, qapp, tmp_path, tile):
        cover = AppTile(name="Game", icon_name="fa5b.steam", color="#1b2838",
                        qicon=QIcon(QPixmap(_header_artwork(tmp_path, width=600, height=900))))
        assert cover._btn.has_cover
        assert cover._btn.size() == tile._btn.size()

    def test_a_cover_shows_its_title_only_while_selected(self, qapp, tmp_path):
        tile = AppTile(name="Game", icon_name="fa5b.steam", color="#1b2838",
                       qicon=QIcon(QPixmap(_header_artwork(tmp_path, width=600, height=900))))
        assert tile._btn._cover_title_shown is False
        tile.set_selected(True)
        assert tile._btn._cover_title_shown is True
        tile.set_selected(False)
        assert tile._btn._cover_title_shown is False

    def test_a_cover_title_ends_above_the_status_light(self, qapp, tmp_path):
        tile = AppTile(name="Game", icon_name="fa5b.steam", color="#1b2838",
                       qicon=QIcon(QPixmap(_header_artwork(tmp_path, width=600, height=900))))
        tile.show_status(AppStatus.STARTING)
        title_bottom = tile._btn.y() + tile._btn.title_top(tile._btn.size(), ICON_SIZE, 20) + 20
        assert title_bottom < tile._status_light.y() + GLOW

    def test_a_square_icon_keeps_the_icon_size(self, tile):
        assert tile._btn.iconSize() == QSize(ICON_SIZE, ICON_SIZE)


class TestColorOrbs:
    def test_the_orbs_are_built_once_and_reused_while_the_tile_resizes(self, tile):
        tile.grab()
        first = tile._btn._icon_orbs()
        tile.set_selected(True)
        tile._apply_scale(1.0)
        tile.grab()
        assert tile._btn._icon_orbs() is first

    def test_only_the_selected_tile_drifts_its_orbs(self, tile):
        tile.show()
        assert not tile._btn._drift.isActive()
        tile.set_selected(True)
        assert tile._btn._drift.isActive()
        tile.set_selected(False)
        assert not tile._btn._drift.isActive()

    def test_a_hidden_selected_tile_stops_drifting(self, tile):
        tile.show()
        tile.set_selected(True)
        tile.hide()
        assert not tile._btn._drift.isActive()

    def test_a_deselected_tile_keeps_the_orbs_where_they_stopped(self, tile):
        tile.show()
        tile.set_selected(True)
        tile.set_selected(False)
        stopped_at = tile._btn._drift_seconds()
        assert tile._btn._drift_seconds() == stopped_at

    def test_still_orbs_are_painted_once_and_reused(self, tile):
        tile.grab()
        first = tile._btn._still_orbs[1].cacheKey()
        tile.grab()
        assert tile._btn._still_orbs[1].cacheKey() == first

    def test_recolouring_repaints_the_still_orbs(self, tile):
        tile.grab()
        before = tile._btn._still_orbs[1].cacheKey()
        tile.set_color("#c0392b")
        tile.grab()
        assert tile._btn._still_orbs[1].cacheKey() != before

    def test_a_cover_tile_has_no_orbs(self, qapp, tmp_path):
        cover = AppTile(name="Game", icon_name="fa5b.steam", color="#1b2838",
                        qicon=QIcon(QPixmap(_header_artwork(tmp_path, width=600, height=900))))
        cover.show()
        cover.set_selected(True)
        assert not cover._btn._drift.isActive()

    def test_a_black_tile_with_a_white_glyph_stays_black(self, tile):
        tile.set_color("#000000")
        tile.show()
        tile.set_selected(True)
        assert not tile._btn.shows_orbs
        assert not tile._btn._drift.isActive()

    def test_a_black_tile_with_a_colourful_icon_keeps_its_orbs(self, qapp, tmp_path):
        colourful = AppTile(name="App", icon_name="fa5s.desktop", color="#000000",
                            qicon=QIcon(QPixmap(_header_artwork(tmp_path, width=64, height=64))))
        assert colourful._btn.shows_orbs

    def test_a_white_glyph_is_shaded_like_the_tile_behind_its_icon(self, tile):
        assert tile._btn.has_colorful_icon is False

    def test_a_colourful_icon_keeps_its_colours_behind_the_icon(self, qapp, tmp_path):
        colourful = AppTile(name="App", icon_name="fa5s.desktop", color="#2e3440",
                            qicon=QIcon(QPixmap(_header_artwork(tmp_path, width=64, height=64))))
        assert colourful._btn.has_colorful_icon is True
        title_top = colourful._btn.title_top(QSize(TILE_W, TILE_H), ICON_SIZE, 20)
        block_top = title_top - TITLE_GAP - ICON_SIZE
        assert abs(block_top - (TILE_H - (title_top + 20))) <= 1

    def test_recolouring_the_tile_recolours_the_orbs_of_a_white_glyph(self, tile):
        before = tile._btn._icon_orbs()
        tile.set_color("#c0392b")
        assert tile._btn._icon_orbs() is not before


class TestLightTile:
    def test_a_white_tile_writes_its_title_in_dark_ink(self, qapp):
        assert styles.tile_ink("#FFFFFF") != styles.colors().text

    def test_a_dark_tile_keeps_the_theme_ink(self, qapp):
        assert styles.tile_ink("#0B1220") == styles.colors().text

    def test_recolouring_to_white_redraws_the_glyph_in_dark_ink(self, tile):
        before = tile._btn.icon().cacheKey()
        tile.set_color("#FFFFFF")
        assert tile._btn.icon().cacheKey() != before

    def test_orbs_on_a_white_tile_darken_instead_of_lighten(self, tile):
        tile.set_color("#FFFFFF")
        assert tile._btn._on_light_tile is True

    def test_a_cover_title_stays_in_theme_ink_on_a_white_tile(self, qapp, tmp_path):
        cover = AppTile(name="Game", icon_name="fa5b.steam", color="#FFFFFF",
                        qicon=QIcon(QPixmap(_header_artwork(tmp_path, width=600, height=900))))
        assert cover._btn._title_ink() == styles.colors().text
