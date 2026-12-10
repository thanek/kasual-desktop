"""Shadows of tiles are painted by the ground they stand on, blurred once and reused frame after frame."""

from unittest.mock import patch

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap
from PyQt6.QtWidgets import QHBoxLayout

from infrastructure.common.qt.desktop import tile_ground
from infrastructure.common.qt.desktop.app_tile import AppTile
from infrastructure.common.qt.desktop.glass_tile import GlassTile
from infrastructure.common.qt.desktop.tile_ground import TileGround
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.scenery import Scenery
from infrastructure.common.qt.ui.system_theme import Family, system_theme
from infrastructure.common.qt.ui.theme import GLASS_THEME, SIMPLE_THEME

ROOM_AROUND = 100


@pytest.fixture
def wear():
    yield styles.use
    styles.use(SIMPLE_THEME)


@pytest.fixture
def cover(qapp):
    picture = QPixmap(600, 900)
    picture.fill(QColor("#336699"))
    return QIcon(picture)


@pytest.fixture
def ground(qapp):
    ground = TileGround()
    QHBoxLayout(ground).setContentsMargins(ROOM_AROUND, ROOM_AROUND, ROOM_AROUND, ROOM_AROUND)
    return ground


def _put_tile(ground, qicon=None, scenery=None):
    tile = AppTile(name="Tile", icon_name="fa5s.desktop", color="#b20710", qicon=qicon, scenery=scenery)
    ground.layout().addWidget(tile)
    ground.resize(ground.sizeHint())
    ground.show()
    ground.layout().activate()
    return tile


def _painted(ground) -> QImage:
    image = QImage(ground.size(), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    ground.render(painter, flags=ground.RenderFlag.DrawChildren)
    painter.end()
    return image


def _darkness_below(tile, ground) -> int:
    face = tile.face_area()
    return _painted(ground).pixelColor(face.center().x(), face.bottom() + 6).alpha()


def test_a_tile_darkens_the_ground_below_it(ground):
    assert _darkness_below(_put_tile(ground), ground) > 0


def test_a_shadow_is_blurred_once_for_many_frames(ground):
    _put_tile(ground)
    _put_tile(ground)
    with patch.object(tile_ground, "blurred", wraps=tile_ground.blurred) as blur:
        for _ in range(3):
            _painted(ground)
    assert blur.call_count <= 1


def test_the_shadow_changes_when_the_tile_is_raised(ground, wear):
    wear(GLASS_THEME)
    tile = _put_tile(ground)
    resting = tile.shadow()
    tile.set_selected(True)
    assert tile.shadow().offset_y > resting.offset_y


def test_no_tile_blurs_itself_while_painting(ground, wear):
    for theme in (SIMPLE_THEME, GLASS_THEME):
        wear(theme)
        tile = _put_tile(ground)
        tile.set_selected(True)
        assert tile.graphicsEffect() is None


def test_a_bare_system_icon_still_casts_a_shadow_of_its_own_shape(ground, wear, cover):
    wear(system_theme(Family.ADWAITA, None))
    icon, game = _put_tile(ground), _put_tile(ground, qicon=cover)
    assert not icon.casts_shadow and icon.graphicsEffect() is not None
    assert game.casts_shadow and game.graphicsEffect() is None


def test_the_shadow_of_a_system_cover_hugs_it_inside_the_unseen_rim(ground, wear, cover):
    wear(system_theme(Family.ADWAITA, None))
    tile = _put_tile(ground, qicon=cover)
    rim = styles.tile_rim_px()
    assert tile.full_face_size() == tile._btn.size().shrunkBy(tile_ground._margins(rim))


def test_no_glass_is_painted_under_a_cover_that_hides_it(ground, wear, cover):
    wear(GLASS_THEME)
    scenery = Scenery(None, "#000000")
    assert _put_tile(ground, qicon=cover, scenery=scenery).findChild(GlassTile) is None
    assert _put_tile(ground, scenery=scenery).findChild(GlassTile) is not None
