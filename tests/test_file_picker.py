"""The pad-driven file picker: walking folders and choosing one of the files it accepts."""

import ctypes
import os
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from PyQt6.QtGui import QColor, QCursor, QImage
from PyQt6.QtWidgets import QLabel

from infrastructure.common.files.folder_listing import ALL_DRIVES
from infrastructure.common.qt.overlays import file_picker
from infrastructure.common.qt.overlays.file_picker import PICTURES, SOUNDS, VIDEOS, FilePicker
from infrastructure.common.qt.ui.picture_preview import PicturePreview
from infrastructure.common.qt.ui.sound_preview import SoundPreview
from infrastructure.common.qt.ui.video_preview import VideoPreview
from kasual_kit.navigation import Event
from tests.pointer import enter


@pytest.fixture
def home(tmp_path):
    (tmp_path / "Pictures").mkdir()
    (tmp_path / "Pictures" / "lake.png").write_bytes(b"")
    (tmp_path / "music").mkdir()
    (tmp_path / ".cache").mkdir()
    (tmp_path / "notes.txt").write_text("")
    (tmp_path / "Beach.JPG").write_bytes(b"")
    (tmp_path / ".hidden.png").write_bytes(b"")
    return tmp_path


def _picker(mock_gamepad, folder, preview=False, kind=PICTURES):
    picked, closed = [], []
    picker = FilePicker("Own picture", folder, kind, picked.append,
                        mock_gamepad, MagicMock(), preview=PicturePreview if preview else None)
    picker.closed.connect(lambda: closed.append(True))
    return picker, picked, closed


def _press(picker, *events):
    for event in events:
        picker._handle_pad(event)


def _names(picker):
    return [row.frame.findChildren(QLabel)[-1].text() for row in picker._rows]


class TestListing:
    def test_offers_the_way_up_then_folders_then_pictures(self, mock_gamepad, home):
        picker, *_ = _picker(mock_gamepad, home)
        assert _names(picker) == ["..", "music", "Pictures", "Beach.JPG"]

    @pytest.mark.skipif(sys.platform != "win32", reason="the hidden attribute is a Windows thing")
    def test_leaves_out_what_windows_marks_hidden(self, mock_gamepad, home):
        hidden = 2
        ctypes.windll.kernel32.SetFileAttributesW(str(home / "music"), hidden)
        picker, *_ = _picker(mock_gamepad, home)
        assert _names(picker) == ["..", "Pictures", "Beach.JPG"]

    def test_starts_past_the_way_up(self, mock_gamepad, home):
        picker, *_ = _picker(mock_gamepad, home)
        assert picker._cursor.index == 1

    def test_shows_where_it_is(self, mock_gamepad, home, monkeypatch):
        monkeypatch.setattr(file_picker, "_MAX_FOLDER_CHARS", len(str(home)))
        picker, *_ = _picker(mock_gamepad, home)
        assert picker._where.text() == str(home)


class TestWalking:
    def test_selecting_a_folder_opens_it(self, mock_gamepad, home):
        picker, picked, _closed = _picker(mock_gamepad, home)
        _press(picker, Event.DOWN, Event.SELECT)
        assert picker.folder == home / "Pictures"
        assert _names(picker) == ["..", "lake.png"]
        assert picked == []

    def test_y_goes_up_and_lands_on_the_folder_it_left(self, mock_gamepad, home):
        picker, _picked, closed = _picker(mock_gamepad, home)
        _press(picker, Event.DOWN, Event.SELECT, Event.ACTIONS)
        assert picker.folder == home
        assert _names(picker)[picker._cursor.index] == "Pictures"
        assert closed == []

    def test_the_way_up_row_goes_up_too(self, mock_gamepad, home):
        picker, *_ = _picker(mock_gamepad, home / "Pictures")
        _press(picker, Event.UP, Event.SELECT)
        assert picker.folder == home

    @pytest.mark.skipif(sys.platform == "win32", reason="a drive has the list of drives above it")
    def test_y_at_the_root_stays_put(self, mock_gamepad):
        picker, picked, closed = _picker(mock_gamepad, Path("/"))
        _press(picker, Event.ACTIONS)
        assert (picker.folder, picked, closed) == (Path("/"), [], [])

    @pytest.mark.skipif(sys.platform != "win32", reason="drives are a Windows thing")
    def test_above_a_drive_lie_all_the_drives(self, mock_gamepad, monkeypatch):
        monkeypatch.setattr(os, "listdrives", lambda: ["C:\\", "D:\\"])
        picker, picked, closed = _picker(mock_gamepad, Path("D:\\"))
        _press(picker, Event.ACTIONS)
        assert _names(picker) == ["C:\\", "D:\\"]
        assert picker._cursor.index == 1
        _press(picker, Event.ACTIONS)
        assert (picker.folder, picked, closed) == (ALL_DRIVES, [], [])
        _press(picker, Event.UP, Event.SELECT)
        assert picker.folder == Path("C:\\")


class TestPicking:
    def test_selecting_a_picture_picks_it_and_closes(self, mock_gamepad, home):
        picker, picked, closed = _picker(mock_gamepad, home)
        _press(picker, Event.DOWN, Event.DOWN, Event.SELECT)
        assert (picked, closed) == ([home / "Beach.JPG"], [True])

    def test_clicking_a_picture_picks_it(self, mock_gamepad, home):
        picker, picked, _closed = _picker(mock_gamepad, home)
        picker._activate_by_pointer(3)
        assert picked == [home / "Beach.JPG"]

    def test_back_closes_without_picking(self, mock_gamepad, home):
        picker, picked, closed = _picker(mock_gamepad, home / "Pictures")
        _press(picker, Event.CANCEL)
        assert (picked, closed) == ([], [True])
        assert mock_gamepad.top_handler() != picker._handle_pad

    def test_an_unreadable_folder_offers_only_the_way_up(self, mock_gamepad, home):
        picker, *_ = _picker(mock_gamepad, home / "gone")
        assert _names(picker) == [".."]


class TestRightStick:
    def test_scrolls_a_long_folder_and_the_cursor_follows(self, mock_gamepad, tmp_path):
        for number in range(60):
            (tmp_path / f"photo{number:02}.png").write_bytes(b"")
        picker, *_ = _picker(mock_gamepad, tmp_path)
        picker.show()
        scrollbar = picker._page.verticalScrollBar()
        _press(picker, *[Event.SCROLL_DOWN] * 5)
        assert scrollbar.value() > 0
        assert picker._cursor.index > 1


class TestPreview:
    @pytest.fixture
    def gallery(self, tmp_path):
        picture = QImage(1920, 1080, QImage.Format.Format_RGB32)
        picture.fill(QColor("#336699"))
        picture.save(str(tmp_path / "lake.png"))
        (tmp_path / "broken.png").write_bytes(b"not a picture")
        (tmp_path / "Album").mkdir()
        return tmp_path

    def _settled(self, qtbot, picker):
        preview = picker._preview
        qtbot.waitUntil(lambda: not preview._rest.isActive())
        return preview._stage, preview._caption.text()

    def test_is_off_unless_asked_for(self, mock_gamepad, gallery):
        picker, *_ = _picker(mock_gamepad, gallery)
        assert picker._preview is None

    def test_shows_the_focused_picture_and_its_size(self, mock_gamepad, gallery, qtbot):
        picker, *_ = _picker(mock_gamepad, gallery, preview=True)
        _press(picker, Event.DOWN, Event.DOWN)
        picture, caption = self._settled(qtbot, picker)
        assert picker._preview.shown == gallery / "lake.png"
        assert not picture.pixmap().isNull()
        assert picture.pixmap().width() <= picture.width()
        assert caption == "1920 × 1080"

    def test_a_folder_shows_nothing(self, mock_gamepad, gallery, qtbot):
        picker, *_ = _picker(mock_gamepad, gallery, preview=True)
        picture, caption = self._settled(qtbot, picker)
        assert picker._preview.shown is None
        assert picture.pixmap().isNull()
        assert caption == ""

    def test_an_unreadable_picture_says_so(self, mock_gamepad, gallery, qtbot):
        picker, *_ = _picker(mock_gamepad, gallery, preview=True)
        _press(picker, Event.DOWN)
        picture, _caption = self._settled(qtbot, picker)
        assert picture.text() == "No preview"

    def test_waits_for_the_cursor_to_rest(self, mock_gamepad, gallery):
        picker, *_ = _picker(mock_gamepad, gallery, preview=True)
        _press(picker, Event.DOWN, Event.DOWN)
        assert picker._preview._stage.pixmap().isNull()
        assert picker._preview._rest.isActive()

    def test_picking_still_works(self, mock_gamepad, gallery):
        picker, picked, _closed = _picker(mock_gamepad, gallery, preview=True)
        _press(picker, Event.DOWN, Event.DOWN, Event.SELECT)
        assert picked == [gallery / "lake.png"]


class TestSounds:
    @pytest.fixture
    def music(self, tmp_path):
        (tmp_path / "Album").mkdir()
        (tmp_path / "rain.OGG").write_bytes(b"")
        (tmp_path / "waves.mp3").write_bytes(b"")
        (tmp_path / "cover.png").write_bytes(b"")
        return tmp_path

    def _picker(self, mock_gamepad, folder):
        heard = []
        picked = []
        picker = FilePicker("Own sound", folder, SOUNDS, picked.append, mock_gamepad, MagicMock(),
                            preview=lambda box: SoundPreview(box, listen=heard.append))
        return picker, picked, heard

    def _settled(self, qtbot, picker):
        qtbot.waitUntil(lambda: not picker._preview._rest.isActive())

    def test_offers_only_sounds(self, mock_gamepad, music):
        picker, *_ = self._picker(mock_gamepad, music)
        assert _names(picker) == ["..", "Album", "rain.OGG", "waves.mp3"]

    def test_listens_to_the_sound_the_cursor_rests_on(self, mock_gamepad, music, qtbot):
        picker, _picked, heard = self._picker(mock_gamepad, music)
        _press(picker, Event.DOWN, Event.DOWN)
        self._settled(qtbot, picker)
        assert heard[-1] == music / "waves.mp3"

    def test_a_folder_is_heard_as_nothing(self, mock_gamepad, music, qtbot):
        picker, _picked, heard = self._picker(mock_gamepad, music)
        _press(picker, Event.DOWN)
        self._settled(qtbot, picker)
        _press(picker, Event.UP)
        self._settled(qtbot, picker)
        assert heard == [music / "rain.OGG", None]

    def test_picks_before_it_closes(self, mock_gamepad, music):
        picker, picked, _heard = self._picker(mock_gamepad, music)
        order = []
        picker.closed.connect(lambda: order.append(list(picked)))
        _press(picker, Event.DOWN, Event.DOWN, Event.SELECT)
        assert order == [[music / "waves.mp3"]]


class _FakeVideoLoop:
    duration_ms = 83_400

    def __init__(self, path, show_frame, on_failure):
        self.path = path
        self.show_frame = show_frame
        self.fail = on_failure
        self.playing = False
        self.closed = False

    def play(self):
        self.playing = True

    def close(self):
        self.closed = True


class TestVideos:
    @pytest.fixture
    def videos(self, monkeypatch):
        made = []

        def build(*arguments):
            made.append(_FakeVideoLoop(*arguments))
            return made[-1]
        monkeypatch.setattr("infrastructure.common.qt.ui.video_preview.VideoLoop", build)
        return made

    @pytest.fixture
    def films(self, tmp_path):
        (tmp_path / "Album").mkdir()
        (tmp_path / "city.MP4").write_bytes(b"")
        (tmp_path / "sea.webm").write_bytes(b"")
        (tmp_path / "cover.png").write_bytes(b"")
        return tmp_path

    def _picker_on_the_city(self, mock_gamepad, films, qtbot):
        picker = FilePicker("Own video", films, VIDEOS, lambda _path: None, mock_gamepad,
                            MagicMock(), preview=VideoPreview)
        _press(picker, Event.DOWN)
        self._settled(qtbot, picker)
        return picker

    def _settled(self, qtbot, picker):
        qtbot.waitUntil(lambda: not picker._preview._rest.isActive())

    def test_offers_only_videos(self, mock_gamepad, films, videos, qtbot):
        picker = self._picker_on_the_city(mock_gamepad, films, qtbot)
        assert _names(picker) == ["..", "Album", "city.MP4", "sea.webm"]

    def test_plays_the_video_the_cursor_rests_on(self, mock_gamepad, films, videos, qtbot):
        picker = self._picker_on_the_city(mock_gamepad, films, qtbot)
        frame = QImage(1920, 1080, QImage.Format.Format_RGB32)
        videos[0].show_frame(frame)
        assert (videos[0].path, videos[0].playing) == (str(films / "city.MP4"), True)
        assert picker._preview._stage.pixmap().width() == picker._preview._stage.width()
        assert picker._preview._caption.text() == "1920 × 1080 · 1:23"

    def test_moving_on_stops_the_previous_video(self, mock_gamepad, films, videos, qtbot):
        picker = self._picker_on_the_city(mock_gamepad, films, qtbot)
        _press(picker, Event.DOWN)
        self._settled(qtbot, picker)
        assert [video.closed for video in videos] == [True, False]

    def test_an_unplayable_video_says_so(self, mock_gamepad, films, videos, qtbot):
        picker = self._picker_on_the_city(mock_gamepad, films, qtbot)
        videos[0].fail()
        assert picker._preview._stage.text() == "No preview"

    @pytest.mark.parametrize("event", [Event.CANCEL, Event.SELECT])
    def test_leaving_the_picker_stops_the_video(self, mock_gamepad, films, videos, qtbot, event):
        picker = self._picker_on_the_city(mock_gamepad, films, qtbot)
        _press(picker, event)
        assert videos[0].closed

    def test_plays_again_once_the_picker_is_back(self, mock_gamepad, films, videos, qtbot):
        picker = self._picker_on_the_city(mock_gamepad, films, qtbot)
        picker.pause()
        assert videos[0].closed
        picker.resume()
        self._settled(qtbot, picker)
        assert (videos[1].path, videos[1].playing) == (str(films / "city.MP4"), True)


class TestHovering:
    def test_moves_the_selection_and_shows_the_preview(self, mock_gamepad, home):
        picker, picked, _closed = _picker(mock_gamepad, home, preview=True)
        enter(picker._rows[3].frame)
        assert picker._cursor.index == 3
        assert picker._preview.shown == home / "Beach.JPG"
        assert picked == []

    def test_a_pointer_parked_since_the_last_pad_press_changes_nothing(self, mock_gamepad, home):
        picker, *_ = _picker(mock_gamepad, home)
        _press(picker, Event.DOWN)
        enter(picker._rows[3].frame, at=QCursor.pos())
        assert picker._cursor.index == 2
