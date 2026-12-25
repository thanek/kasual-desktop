"""Tiles wear the active theme's face: a solid card, a pane of glass or a desktop icon."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QColor, QIcon, QPixmap

from infrastructure.common.qt.desktop.app_tile import AppTile
from infrastructure.common.qt.desktop.glass_tile import GlassTile
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.glass_lens import Lens, bend
from infrastructure.common.qt.ui.scenery import Scenery
from infrastructure.common.qt.ui.system_theme import Family, system_theme
from infrastructure.common.qt.ui.theme import GLASS_THEME, SIMPLE_THEME

ACCENT = "#3584e4"


@pytest.fixture
def wear():
    def wear_theme(theme):
        styles.use(theme)
    yield wear_theme
    styles.use(SIMPLE_THEME)


@pytest.fixture
def scenery(qapp):
    picture = QPixmap(64, 48)
    picture.fill(QColor("#336699"))
    return Scenery(picture, "#000000")


def _tile(scenery=None):
    return AppTile(name="Tile", icon_name="fa5s.desktop", color="#b20710", scenery=scenery)


class TestGlassFace:
    def test_a_glass_tile_stands_on_a_pane_of_glass_the_size_of_its_button(self, wear, scenery):
        wear(GLASS_THEME)
        tile = _tile(scenery)
        glass = tile.findChild(GlassTile)
        assert glass is not None
        assert glass.geometry() == tile._btn.geometry()

    def test_the_pane_grows_with_the_tile_when_it_is_raised(self, wear, scenery):
        wear(GLASS_THEME)
        tile = _tile(scenery)
        tile._apply_scale(1.0)
        assert tile.findChild(GlassTile).geometry() == tile._btn.geometry()

    def test_the_button_itself_is_see_through(self, wear, scenery):
        wear(GLASS_THEME)
        assert "background-color: transparent" in _tile(scenery)._btn.styleSheet()

    def test_the_pane_paints_over_any_scenery(self, wear, scenery):
        wear(GLASS_THEME)
        tile = _tile(scenery)
        tile._apply_scale(1.0)
        assert not tile.grab().isNull()

    def test_without_scenery_no_pane_is_made(self, wear):
        wear(GLASS_THEME)
        assert _tile().findChild(GlassTile) is None


class TestOtherFaces:
    def test_a_simple_tile_is_a_card_in_its_own_colour(self, scenery):
        tile = _tile(scenery)
        assert tile.findChild(GlassTile) is None
        assert "background-color: #b20710" in tile._btn.styleSheet()

    def test_a_system_tile_is_a_panel_in_the_desktops_colours(self, wear, scenery):
        wear(system_theme(Family.ADWAITA, ACCENT))
        tile = _tile(scenery)
        assert tile.findChild(GlassTile) is None
        assert "background-color: #36363a" in tile._btn.styleSheet()
        assert "2px solid #48484c" in tile._btn.styleSheet()

    @pytest.mark.parametrize("family", Family)
    def test_nothing_shows_through_a_system_tile(self, wear, family):
        wear(system_theme(family, None))
        tile = _tile()
        for selected in (False, True):
            tile.set_selected(selected)
            assert tile._btn.grab().toImage().pixelColor(20, 60).alpha() == 255

    def test_a_system_cover_has_no_panel_around_it_until_chosen(self, wear, qapp):
        wear(system_theme(Family.ADWAITA, ACCENT))
        cover = QPixmap(600, 900)
        cover.fill(QColor("#336699"))
        tile = AppTile(name="Game", icon_name="", color="#b20710", qicon=QIcon(cover))
        assert "background-color: transparent" in tile._btn.styleSheet()

    def test_a_chosen_system_tile_is_framed_in_the_accent(self, wear, scenery):
        wear(system_theme(Family.ADWAITA, ACCENT))
        tile = _tile(scenery)
        tile.set_selected(True)
        assert "rgba(53, 132, 228" in tile._btn.styleSheet()


class TestLens:
    LENS = Lens(refraction=27, bevel=52, blur=8)

    def test_the_rim_bends_by_the_full_refraction(self):
        assert bend(self.LENS, 0) == pytest.approx(27, rel=1e-2)

    def test_past_the_bevel_nothing_bends(self):
        assert bend(self.LENS, 52) == pytest.approx(0)

    def test_bending_fades_inwards(self):
        depths = [0, 2, 5, 10, 20, 40]
        bends = [bend(self.LENS, depth) for depth in depths]
        assert bends == sorted(bends, reverse=True)


class TestScenery:
    def test_it_fits_the_window(self, scenery):
        scenery.fit(QSize(200, 100))
        assert scenery.blurred(0).size() == QSize(200, 100)

    def test_a_blur_is_made_once_per_radius(self, scenery):
        scenery.fit(QSize(200, 100))
        assert scenery.blurred(8) is scenery.blurred(8)
        assert scenery.blurred(8).size() == QSize(200, 100)

    def test_a_new_size_forgets_old_blurs(self, scenery):
        scenery.fit(QSize(200, 100))
        old = scenery.blurred(8)
        scenery.fit(QSize(300, 100))
        assert scenery.blurred(8) is not old
        assert scenery.blurred(8).size() == QSize(300, 100)

    def test_without_a_picture_it_is_the_fill_colour(self, qapp):
        bare = Scenery(None, "#123456")
        bare.fit(QSize(20, 10))
        assert bare.blurred(0).toImage().pixelColor(5, 5).name() == "#123456"
