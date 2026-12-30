"""How far a picture can be zoomed in and out, and how sharp it is."""

import pytest
from PyQt6.QtCore import QSize
from PyQt6.QtGui import QColor, QImage, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication

from image_mode import ImageMode

IN, OUT = 1.2, 1 / 1.2


@pytest.fixture
def picture_of(qtbot, tmp_path):
    def show(width, height):
        file = tmp_path / "picture.png"
        pixmap = QPixmap(width, height)
        pixmap.fill()
        pixmap.save(str(file))
        picture = ImageMode(file)
        qtbot.addWidget(picture)
        return picture
    return show


def _zoom_to_the_limit(picture, factor):
    for _ in range(60):
        picture._zoom_by(factor)


@pytest.mark.parametrize("size", [(20, 10), (640, 480), (3000, 2000)])
def test_a_picture_grows_to_four_screens_at_most(picture_of, size):
    picture = picture_of(*size)
    _zoom_to_the_limit(picture, IN)
    screen = QApplication.primaryScreen().size()
    in_screens = max(size[0] * picture._zoom / screen.width(), size[1] * picture._zoom / screen.height())
    assert in_screens == pytest.approx(4)


def test_a_huge_picture_can_still_be_seen_at_its_actual_size(picture_of):
    picture = picture_of(QApplication.primaryScreen().size().width() * 6, 100)
    _zoom_to_the_limit(picture, IN)
    assert picture._zoom == 1.0


@pytest.mark.parametrize("size", [(64, 64), (3000, 2000)])
def test_a_picture_shrinks_to_a_quarter_of_the_size_it_opened_at(picture_of, size):
    picture = picture_of(*size)
    opened_at = picture._zoom
    _zoom_to_the_limit(picture, OUT)
    assert picture._zoom == opened_at / 4


def _painted(picture, screen_scale):
    screen = QImage(picture.size() * screen_scale, QImage.Format.Format_RGB32)
    screen.setDevicePixelRatio(screen_scale)
    screen.fill(0)
    painter = QPainter(screen)
    picture._paint_picture(painter, screen_scale)
    painter.end()
    return screen


def _one_pixel_stripes(width, height):
    stripes = QImage(width, height, QImage.Format.Format_RGB32)
    stripes.fill(QColor("white"))
    painter = QPainter(stripes)
    for x in range(0, width, 2):
        painter.fillRect(x, 0, 1, height, QColor("black"))
    painter.end()
    return stripes


@pytest.mark.parametrize("screen_scale", [1.0, 1.5, 2.0])
def test_a_picture_as_big_as_the_screen_keeps_every_pixel(picture_of, screen_scale):
    picture = picture_of(300, 150)
    picture.resize(QSize(300, 150) / screen_scale)
    picture._pixmap = QPixmap.fromImage(_one_pixel_stripes(300, 150))
    picture._zoom = 1 / screen_scale
    assert _painted(picture, screen_scale) == _one_pixel_stripes(300, 150)


def test_a_shrunk_picture_takes_no_more_than_the_screen_shows(picture_of):
    picture = picture_of(3000, 2000)
    picture._zoom = 0.1
    _painted(picture, 1.5)
    assert picture._shrunk.size() == QSize(450, 300)


def test_an_enlarged_picture_is_not_copied(picture_of):
    picture = picture_of(640, 480)
    _zoom_to_the_limit(picture, IN)
    _painted(picture, 1.5)
    assert picture._shrunk.isNull()


def test_a_rotated_square_picture_is_painted_anew(picture_of):
    picture = picture_of(300, 300)
    picture.resize(100, 100)
    picture._pixmap = QPixmap.fromImage(_one_pixel_stripes(300, 300))
    QPainter(picture._pixmap).fillRect(0, 0, 300, 150, QColor("red"))
    picture._zoom = 1 / 3
    before = _painted(picture, 1.0)
    picture._rotate_cw()
    picture._zoom = 1 / 3
    assert _painted(picture, 1.0) != before


def test_an_unreadable_picture_can_be_zoomed_without_harm(qtbot, tmp_path):
    picture = ImageMode(tmp_path / "missing.png")
    qtbot.addWidget(picture)
    picture._zoom_by(IN)
    picture.grab()
