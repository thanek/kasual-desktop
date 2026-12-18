from PyQt6.QtCore import QRect
from PyQt6.QtGui import QColor, QImage, QPainter

from tests.behavioral.harness.screen_probe import _cells_off_colour, _kd_screen, _regions

FLOOD = QColor(255, 0, 255)


def _screen(width=400, height=200) -> QImage:
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(FLOOD)
    return image


def _paint(image: QImage, rect: QRect, color: QColor) -> None:
    painter = QPainter(image)
    painter.fillRect(rect, color)
    painter.end()


def _foreign(image: QImage) -> list[QRect]:
    off, _, _ = _cells_off_colour(image, FLOOD)
    return _regions(off)


class TestForeignRegions:
    def test_a_flooded_screen_holds_nothing_foreign(self):
        assert _foreign(_screen()) == []

    def test_a_panel_along_the_bottom_is_one_region(self):
        image = _screen()
        _paint(image, QRect(0, 180, 400, 20), QColor(30, 30, 30))
        assert _foreign(image) == [QRect(0, 180, 400, 20)]

    def test_separate_intruders_are_separate_regions_largest_first(self):
        image = _screen()
        _paint(image, QRect(0, 0, 400, 20), QColor(30, 30, 30))
        _paint(image, QRect(300, 100, 40, 40), QColor(200, 200, 200))
        assert _foreign(image) == [QRect(0, 0, 400, 20), QRect(300, 100, 40, 40)]

    def test_colour_drift_within_tolerance_is_still_kd(self):
        image = _screen()
        _paint(image, QRect(0, 0, 400, 200), QColor(240, 12, 245))
        assert _foreign(image) == []


class TestKdScreen:
    def test_kd_screen_is_cut_out_of_a_wider_capture(self):
        capture = QImage(800, 200, QImage.Format.Format_RGB32)
        assert _kd_screen(capture, [400, 0, 400, 200]).width() == 400

    def test_a_capture_smaller_than_the_screen_is_taken_whole(self):
        capture = QImage(200, 100, QImage.Format.Format_RGB32)
        assert _kd_screen(capture, [0, 0, 400, 200]).size() == capture.size()
