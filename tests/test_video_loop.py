"""A silent looping video: frames thinned out to what the desktop needs, and a word when it cannot play."""

import shutil
import subprocess

import pytest
from PyQt6.QtCore import QCoreApplication, QEvent

from infrastructure.common.qt.ui.video_loop import VideoLoop

WAIT_MS = 10_000

# pytest-qt swaps Qt's message handler around each test, racing the FFmpeg threads that log through it.
pytestmark = pytest.mark.no_qt_log


@pytest.fixture
def loops():
    made = []

    def build(path):
        frames, failures = [], []
        loop = VideoLoop(str(path), frames.append, lambda: failures.append(True))
        made.append(loop)
        return loop, frames, failures
    yield build
    for loop in (loop for loop in made if not loop._closed):
        loop.close()
    _delete_closed_players_with_their_ffmpeg_threads()


def _delete_closed_players_with_their_ffmpeg_threads():
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)


@pytest.fixture
def half_a_second_at_60_fps(tmp_path):
    if shutil.which("ffmpeg") is None:
        pytest.skip("no ffmpeg to make a video with")
    path = tmp_path / "red.avi"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x36:r=60:d=0.5",
                    "-c:v", "mjpeg", str(path)], check=True)
    return path


def test_starts_over_when_it_ends(loops, half_a_second_at_60_fps, qtbot):
    loop, frames, failures = loops(half_a_second_at_60_fps)
    frames_in_one_pass = 30
    loop.play()
    qtbot.waitUntil(lambda: len(frames) > frames_in_one_pass, timeout=WAIT_MS)
    assert failures == []
    assert frames[0].pixelColor(5, 5).red() > 200


def test_stands_still_while_paused(loops, half_a_second_at_60_fps, qtbot):
    loop, frames, _failures = loops(half_a_second_at_60_fps)
    loop.play()
    qtbot.waitUntil(lambda: len(frames) > 2, timeout=WAIT_MS)
    loop.pause()
    qtbot.wait(100)
    seen = len(frames)
    qtbot.wait(200)
    assert len(frames) == seen


def test_shows_nothing_more_once_closed(loops, half_a_second_at_60_fps, qtbot):
    loop, frames, _failures = loops(half_a_second_at_60_fps)
    loop.play()
    qtbot.waitUntil(lambda: len(frames) > 2, timeout=WAIT_MS)
    loop.close()
    seen = len(frames)
    qtbot.wait(200)
    assert len(frames) == seen


def test_thins_out_fast_videos_to_every_second_frame(loops, tmp_path):
    loop, *_ = loops(tmp_path / "city.mp4")
    frames_at_60_fps = [round(number * 1_000_000 / 60) for number in range(6)]
    shown = []
    for start in frames_at_60_fps:
        if loop._is_due(start):
            loop._shown_at_us = start
            shown.append(frames_at_60_fps.index(start))
    assert shown == [0, 2, 4]


def test_a_file_that_is_no_video_fails(loops, tmp_path, qtbot):
    (tmp_path / "broken.mp4").write_bytes(b"not a video")
    _loop, frames, failures = loops(tmp_path / "broken.mp4")
    qtbot.waitUntil(lambda: failures != [], timeout=WAIT_MS)
    assert frames == []


def test_a_sound_without_a_picture_fails(loops, tmp_path, qtbot):
    import wave
    with wave.open(str(tmp_path / "song.mp4"), "wb") as song:
        song.setnchannels(1)
        song.setsampwidth(2)
        song.setframerate(8000)
        song.writeframes(b"\0" * 16000)
    _loop, frames, failures = loops(tmp_path / "song.mp4")
    qtbot.waitUntil(lambda: failures != [], timeout=WAIT_MS)
    assert frames == []
