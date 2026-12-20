"""An animated wallpaper drawn by a fragment shader off screen, still while paused, and the pictures it samples its colours from."""

import pytest
from PyQt6.QtCore import QSize
from PyQt6.QtGui import QColor, QImage

from domain.appearance.animation_tuning import Setting, Tuning
from domain.appearance.palette import NIGHT_SKY, Palette
from domain.appearance.wallpaper import Animation, AnimatedWallpaper
from infrastructure.common.qt.ui.animated_backdrop import animated_backdrop
from infrastructure.common.qt.ui.picture_pixels import picture_pixels
from infrastructure.common.qt.ui.scenery import Scenery

SIZE = QSize(320, 180)
EMBERS = Palette(ground=(60, 8, 4), lights=((200, 60, 10),) * 5)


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


class TestRestyle:
    @pytest.fixture
    def nebula(self):
        shown = []
        backdrop = animated_backdrop(AnimatedWallpaper(Animation.NEBULA, NIGHT_SKY, None),
                                     lambda: SIZE, shown.append)
        if backdrop is None:
            pytest.skip("no desktop OpenGL on this platform")
        yield backdrop, shown
        backdrop.close()

    def test_new_colours_show_at_once_while_playing(self, nebula):
        backdrop, shown = nebula
        backdrop.play()
        backdrop.restyle(AnimatedWallpaper(Animation.NEBULA, EMBERS, None))
        corner = shown[-1].pixelColor(0, 0)
        assert len(shown) == 2
        assert corner.red() > corner.blue()

    def test_a_paused_animation_stays_still_when_restyled(self, nebula):
        backdrop, shown = nebula
        backdrop.restyle(AnimatedWallpaper(Animation.NEBULA, EMBERS, None))
        assert shown == []

    @pytest.mark.parametrize("setting", [Setting.SIZE, Setting.SWIRL, Setting.CONTRAST])
    def test_each_setting_changes_the_picture(self, nebula, setting):
        backdrop, shown = nebula
        backdrop.play()
        backdrop.pause()
        backdrop.play()
        backdrop.restyle(AnimatedWallpaper(Animation.NEBULA, NIGHT_SKY, None,
                                           Tuning().with_level(setting, 200)))
        assert shown[-1] != shown[-2]

    def test_a_slower_animation_moves_less_in_the_same_time(self, qtbot):
        def moved_after(tuning):
            shown = []
            backdrop = animated_backdrop(AnimatedWallpaper(Animation.DRIFTING_LIGHTS, NIGHT_SKY, None, tuning),
                                         lambda: SIZE, shown.append)
            if backdrop is None:
                pytest.skip("no desktop OpenGL on this platform")
            backdrop.play()
            qtbot.wait(300)
            backdrop.pause()
            backdrop.close()
            return backdrop._seconds
        assert moved_after(Tuning().with_level(Setting.SPEED, 25)) < moved_after(Tuning()) / 2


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
