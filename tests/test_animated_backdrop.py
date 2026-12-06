"""An animated wallpaper drawn by a fragment shader off screen, still while paused, and the pictures it samples its colours from."""

import pytest
from PyQt6.QtCore import QSize
from PyQt6.QtGui import QColor, QImage

from domain.appearance.palette import NIGHT_SKY
from domain.appearance.wallpaper import Animation, AnimatedWallpaper
from infrastructure.common.qt.ui.animated_backdrop import animated_backdrop
from infrastructure.common.qt.ui.picture_pixels import picture_pixels
from infrastructure.common.qt.ui.scenery import Scenery

SIZE = QSize(320, 180)


@pytest.fixture(params=list(Animation))
def frames(request):
    shown = []
    backdrop = animated_backdrop(AnimatedWallpaper(request.param, NIGHT_SKY, None),
                                 lambda: SIZE, shown.append)
    if backdrop is None:
        pytest.skip("no desktop OpenGL on this platform")
    yield backdrop, shown
    backdrop.close()


class TestAnimatedBackdrop:
    def test_draws_a_frame_as_soon_as_it_plays(self, frames):
        backdrop, shown = frames
        backdrop.play()
        assert len(shown) == 1
        assert shown[0].size() == SIZE

    def test_glows_in_its_palette(self, frames):
        backdrop, shown = frames
        backdrop.play()
        corner = shown[0].pixelColor(0, 0)
        assert corner.blue() >= corner.red()

    def test_keeps_drawing_while_playing(self, frames, qtbot):
        backdrop, shown = frames
        backdrop.play()
        qtbot.waitUntil(lambda: len(shown) >= 3)

    def test_stands_still_while_paused(self, frames, qtbot):
        backdrop, shown = frames
        backdrop.play()
        backdrop.pause()
        qtbot.wait(100)
        assert len(shown) == 1
        assert not backdrop.playing


class TestScenery:
    def test_shows_a_moving_frame_behind_the_tiles(self):
        scenery = Scenery(None, "#000000")
        scenery.fit(SIZE)
        frame = QImage(SIZE, QImage.Format.Format_RGB32)
        frame.fill(QColor("#336699"))
        scenery.show(frame)
        assert scenery.blurred(8).toImage().pixelColor(160, 90).name() == "#336699"


class TestPicturePixels:
    def test_reads_a_small_copy_of_the_picture(self, tmp_path):
        picture = QImage(1920, 1080, QImage.Format.Format_RGB32)
        picture.fill(QColor(200, 80, 20))
        picture.save(str(tmp_path / "sunset.png"))
        pixels = picture_pixels(str(tmp_path / "sunset.png"))
        assert 0 < len(pixels) <= 64 * 64
        assert set(pixels) == {(200, 80, 20)}

    def test_an_unreadable_picture_has_no_colours(self, tmp_path):
        (tmp_path / "broken.png").write_bytes(b"not a picture")
        assert picture_pixels(str(tmp_path / "broken.png")) == []
