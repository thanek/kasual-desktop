"""How far a picture can be zoomed in and out."""

import pytest
from PyQt6.QtGui import QPixmap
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
    in_screens = max(picture._scaled.width() / screen.width(), picture._scaled.height() / screen.height())
    assert in_screens == pytest.approx(4, abs=0.02)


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


def test_a_picture_at_its_limit_is_not_scaled_again(picture_of):
    picture = picture_of(640, 480)
    _zoom_to_the_limit(picture, IN)
    scaled = picture._scaled
    picture._zoom_by(IN)
    assert picture._scaled is scaled


def test_an_unreadable_picture_can_be_zoomed_without_harm(qtbot, tmp_path):
    picture = ImageMode(tmp_path / "missing.png")
    qtbot.addWidget(picture)
    picture._zoom_by(IN)
    assert picture._scaled.isNull()
