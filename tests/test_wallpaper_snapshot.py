import os

from PyQt6.QtGui import QColor, QImage, QPixmap

from infrastructure.common.qt.ui.wallpaper_snapshot import save_wallpaper_snapshot


def _plain(width, height):
    picture = QPixmap(width, height)
    picture.fill(QColor("#336699"))
    return picture


def _noise(width, height):
    pixels = os.urandom(width * height * 4)
    return QPixmap.fromImage(QImage(pixels, width, height, QImage.Format.Format_RGB32).copy())


class TestWallpaperSnapshot:
    def test_is_saved_as_it_looks(self, qapp, tmp_path):
        saved = QImage(save_wallpaper_snapshot(_plain(1280, 720), tmp_path))
        assert (saved.width(), saved.height()) == (1280, 720)
        assert abs(saved.pixelColor(10, 10).blue() - 0x99) < 4

    def test_a_4k_wallpaper_is_shrunk(self, qapp, tmp_path):
        saved = QImage(save_wallpaper_snapshot(_plain(3840, 2160), tmp_path))
        assert (saved.width(), saved.height()) == (1920, 1080)

    def test_a_picture_too_large_for_a_native_message_is_left_out(self, qapp, tmp_path):
        path = save_wallpaper_snapshot(_noise(1920, 1080), tmp_path)
        assert path is None or os.path.getsize(path) <= 700_000

    def test_no_wallpaper_leaves_no_file(self, qapp, tmp_path):
        assert save_wallpaper_snapshot(QPixmap(), tmp_path) is None
        assert list(tmp_path.iterdir()) == []

    def test_a_missing_folder_does_not_stop_the_launch(self, qapp, tmp_path):
        assert save_wallpaper_snapshot(_plain(10, 10), tmp_path / "gone") is None
