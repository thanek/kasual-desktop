"""File Browser's hint bar steps aside while Kasual Desktop holds the pad."""

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QLabel

import screen_hints
from file_browser import FileBrowserWindow
from kasual_kit.hint_bar import HintBarWidget
from kasual_kit.key_presses import Key, press
from kasual_kit.pad_controls import PadFamily


@pytest.fixture
def window(qapp, qtbot):
    browser = FileBrowserWindow()
    qtbot.addWidget(browser)
    browser.show()
    return browser


def test_bar_is_shown_while_the_app_has_the_pad(window):
    assert window._hint_bar.isVisible()


def test_bar_hides_under_kasual_desktop_and_comes_back(window):
    window.step_aside_for_kasual_desktop(True)
    assert not window._hint_bar.isVisible()
    window.step_aside_for_kasual_desktop(False)
    assert window._hint_bar.isVisible()


@pytest.fixture
def video(window, tmp_path):
    from video_mode import VideoMode
    mode = VideoMode(tmp_path / "missing.mp4")
    window._open_media_mode(mode, "missing.mp4")
    return mode


def test_playing_video_hides_the_bar_until_the_controls_show(window, video):
    assert not window._hint_bar.isVisible()
    video._show_controls()
    assert window._hint_bar.isVisible()
    video._hide_controls()
    assert not window._hint_bar.isVisible()


def test_a_video_leaves_up_and_down_to_moving_between_files(video):
    assert not video.handle_key(Qt.Key.Key_Up)
    assert not video.handle_key(Qt.Key.Key_Down)


def test_audio_keeps_the_bar(window, tmp_path):
    from video_mode import VideoMode
    window._open_media_mode(VideoMode(tmp_path / "missing.mp3", is_audio=True), "missing.mp3")
    assert window._hint_bar.isVisible()


def test_closing_the_video_brings_the_bar_back(window, video):
    window._close_media()
    assert window._hint_bar.isVisible()


def test_a_replaced_video_no_longer_steers_the_bar(window, video, tmp_path):
    from image_mode import ImageMode
    window._open_media_mode(ImageMode(tmp_path / "missing.png"), "missing.png")
    video._hide_controls()
    assert window._hint_bar.isVisible()


def test_kasual_desktop_in_front_wins_over_the_controls(window, video):
    video._show_controls()
    window.step_aside_for_kasual_desktop(True)
    assert not window._hint_bar.isVisible()


def test_video_controls_sit_above_the_hint_bar(monkeypatch):
    from kasual_kit.hint_bar import BAR_HEIGHT
    from video_mode import _BAR_H, _controls_top
    monkeypatch.setenv("KD_HINT_BAR_MARGIN", "32")
    assert _controls_top(1080) + _BAR_H < 1080 - 32 - BAR_HEIGHT


@pytest.mark.parametrize("family, glyph", [
    ("xbox", "X"), ("playstation", "□"), ("nintendo", "Y"),
])
def test_sort_button_names_the_left_face_button_of_the_pad(window, family, glyph):
    window.show_glyphs_for(PadFamily(family))
    assert window._sort_btn.toolTip() == f"Sort ({glyph})"


@pytest.fixture
def bar(window, qtbot):
    window._hint_bar = HintBarWidget()
    qtbot.addWidget(window._hint_bar)
    window.show_glyphs_for(PadFamily.PLAYSTATION)
    window._refresh_hints()
    return window._hint_bar


def _glyphs(bar):
    hints = [bar._row.itemAt(i).widget() for i in range(bar._row.count())]
    return {label.text() for hint in filter(None, hints) for label in hint.findChildren(QLabel)}


def test_a_key_of_the_keyboard_turns_the_hints_to_keys(window, bar):
    assert {"✕", "○", "□", "△"} <= _glyphs(bar)
    QTest.keyClick(window, Qt.Key.Key_Down)
    assert {"Enter", "Esc", "S", "H"} <= _glyphs(bar)
    assert "✕" not in _glyphs(bar)


def test_the_pad_turns_the_hints_back_to_its_glyphs(window, bar):
    QTest.keyClick(window, Qt.Key.Key_Down)
    window.pad_used()
    assert "✕" in _glyphs(bar)


def test_a_key_the_pad_stands_for_is_not_the_keyboard(window, bar):
    press(Key.DOWN, window)
    assert "✕" in _glyphs(bar)


@pytest.mark.parametrize("hints", [
    screen_hints.FILES, screen_hints.SIDEBAR, screen_hints.TOPBAR, screen_hints.SORT_MENU,
    screen_hints.IMAGE, screen_hints.VIDEO, screen_hints.INFO,
])
def test_every_hint_but_the_menu_names_its_key(hints):
    assert all(hint.key for hint in (*hints.actions, *hints.bumpers, *hints.triggers))
