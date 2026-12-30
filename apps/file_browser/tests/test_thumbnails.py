"""Thumbnails of local files: shared with the desktop, made by its programs or by us."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from PyQt6.QtGui import QColor, QImage

from file_browser import FileBrowserWindow
from thumbnail_cache import THUMBNAIL_PX, find_thumbnail, store_thumbnail, uri_of
from thumbnail_programs import make_thumbnail, registered_commands
from thumbnails import Thumbnailer, is_pictured

of_a_linux_desktop = pytest.mark.skipif(
    sys.platform == "win32", reason="Windows shares no thumbnails or thumbnailers this way")

BY_THE_DESKTOP, BY_US = "#00ff00", "#ff0000"


def _picture(path: Path, width=1000, height=500, color=BY_US) -> Path:
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor(color))
    assert image.save(str(path), "PNG")
    return path


def _color(image: QImage) -> str:
    return image.pixelColor(image.width() // 2, image.height() // 2).name()


@pytest.fixture(autouse=True)
def desktop_registers(qapp, tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    (data_dir / "thumbnailers").mkdir(parents=True)
    monkeypatch.setenv("XDG_DATA_DIRS", str(data_dir))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    registered_commands.cache_clear()

    def register(command: str, mime: str = "image/png", try_exec: str = sys.executable) -> None:
        (data_dir / "thumbnailers" / "test.thumbnailer").write_text(
            f"[Thumbnailer Entry]\nTryExec={try_exec}\nExec={command}\nMimeType={mime};\n")
        registered_commands.cache_clear()

    yield register
    registered_commands.cache_clear()


@pytest.fixture
def program_of_the_desktop(tmp_path):
    ready_made = _picture(tmp_path / "ready_made.png", 256, 128, BY_THE_DESKTOP)
    program = tmp_path / "program.py"
    program.write_text(f"import shutil, sys\nshutil.copy({str(ready_made)!r}, sys.argv[2])\n")
    return f"{sys.executable} {program} %u %o %s"


@of_a_linux_desktop
def test_a_file_is_named_as_glib_names_it():
    assert uri_of(Path("/v/Film (2020), it's a+b 100%.mp4")) == "file:///v/Film%20(2020),%20it's%20a+b%20100%25.mp4"


def test_a_stored_thumbnail_is_found_until_the_file_changes(tmp_path):
    file = _picture(tmp_path / "photo (1).png")
    store_thumbnail(file, QImage(str(file)))
    stored = find_thumbnail(file)
    assert QImage(str(stored)).text("Thumb::URI") == uri_of(file)
    os.utime(file, (1, 1))
    assert find_thumbnail(file) is None


def test_storing_leaves_no_unfinished_files(tmp_path):
    file = _picture(tmp_path / "photo.png")
    store_thumbnail(file, QImage(str(file)))
    assert list(find_thumbnail(file).parent.iterdir()) == [find_thumbnail(file)]


@of_a_linux_desktop
def test_the_program_of_the_desktop_comes_first(tmp_path, desktop_registers, program_of_the_desktop):
    desktop_registers(program_of_the_desktop)
    assert _color(make_thumbnail(_picture(tmp_path / "a.png"), "image/png")) == BY_THE_DESKTOP


@pytest.mark.parametrize("command, try_exec", [
    (f"{sys.executable} -c 'raise SystemExit(1)' %u %o", sys.executable),
    ("no-such-program %u %o", "no-such-program"),
])
def test_we_make_a_picture_the_desktop_does_not(tmp_path, desktop_registers, command, try_exec):
    desktop_registers(command, try_exec=try_exec)
    thumbnail = make_thumbnail(_picture(tmp_path / "a.png"), "image/png")
    assert _color(thumbnail) == BY_US
    assert (thumbnail.width(), thumbnail.height()) == (THUMBNAIL_PX, THUMBNAIL_PX // 2)


def test_a_small_picture_is_not_blown_up(tmp_path):
    assert make_thumbnail(_picture(tmp_path / "a.png", 20, 10), "image/png").width() == 20


@pytest.mark.parametrize("name, mime", [("a.png", "image/png"), ("a.mp4", "video/mp4")])
def test_a_broken_file_has_no_thumbnail(tmp_path, name, mime):
    (tmp_path / name).write_text("not a picture")
    assert make_thumbnail(tmp_path / name, mime) is None


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg to make a video")
def test_we_take_a_frame_of_a_video_the_desktop_has_no_program_for(tmp_path):
    video = tmp_path / "a.avi"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=640x360:d=2",
                    "-c:v", "mjpeg", str(video)], check=True)
    thumbnail = make_thumbnail(video, "video/x-msvideo")
    assert (thumbnail.width(), thumbnail.height()) == (256, 144)
    assert thumbnail.pixelColor(100, 70).red() > 200


@of_a_linux_desktop
@pytest.mark.parametrize("name, mime", [("song.mp3", "audio/mpeg"), ("paper.pdf", "application/pdf")])
def test_other_files_get_a_thumbnail_only_from_the_desktop(
        tmp_path, desktop_registers, program_of_the_desktop, name, mime):
    file = tmp_path / name
    file.touch()
    assert not is_pictured(file)
    assert make_thumbnail(file, mime) is None
    desktop_registers(program_of_the_desktop, mime=mime)
    assert is_pictured(file)
    assert _color(make_thumbnail(file, mime)) == BY_THE_DESKTOP


def test_a_file_that_failed_is_not_tried_again(tmp_path, monkeypatch):
    broken = tmp_path / "a.png"
    broken.write_text("not a picture")
    tries = []
    monkeypatch.setattr("thumbnails.make_thumbnail", lambda path, mime: tries.append(path))
    thumbnailer = Thumbnailer()
    thumbnailer._thumbnail_of(broken)
    thumbnailer._thumbnail_of(broken)
    assert tries == [broken]


@pytest.fixture
def browser(qtbot):
    window = FileBrowserWindow()
    qtbot.addWidget(window)
    return window


def _icon_color(browser, name):
    row = next(r for r in range(browser._file_list.count()) if browser._file_list.item(r).text() == name)
    image = browser._file_list.item(row).icon().pixmap(128, 128).toImage()
    return image.pixelColor(image.width() // 2, image.height() * 7 // 8).name()


def test_thumbnails_come_to_the_files_they_show(browser, qtbot, tmp_path):
    folder = tmp_path / "photos"
    folder.mkdir()
    _picture(folder / "a.png", color="#112233")
    (folder / "b.txt").touch()
    _picture(folder / "c.png", color="#445566")
    browser._navigate(folder)
    qtbot.waitUntil(lambda: not browser._rows_awaiting_thumbnails, timeout=10000)
    assert (_icon_color(browser, "a.png"), _icon_color(browser, "c.png")) == ("#112233", "#445566")
    assert browser.snapshot()["thumbnails"] == ["a.png", "c.png"]


def test_a_thumbnail_late_for_its_folder_is_dropped(browser, tmp_path):
    folder = tmp_path / "photos"
    folder.mkdir()
    file = _picture(folder / "a.png")
    browser._navigate(folder)
    browser._navigate(tmp_path)
    browser._rows_awaiting_thumbnails.clear()
    browser._on_thumbnail_ready(file, QImage(str(file)))
