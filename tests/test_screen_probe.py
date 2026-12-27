import sys
import threading

import pytest
from PyQt6.QtCore import QRect
from PyQt6.QtGui import QColor, QImage, QPainter

from tests.behavioral.harness import report
from tests.behavioral.harness.report import ScenarioAborted
from tests.behavioral.harness.screen_capture import _run
from tests.behavioral.harness.screen_probe import (ScreenProbe, _cells_off_colour,
                                                   _image_once_written, _kd_screen, _regions)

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


class TestCaptureFile:
    def test_an_image_written_after_the_tool_returned_is_still_read(self, tmp_path):
        path = str(tmp_path / 'late.png')
        writer = threading.Timer(0.3, lambda: _screen().save(path))
        writer.start()
        image = _image_once_written(path)
        writer.join()
        assert not image.isNull()

    def test_a_failing_tool_reports_what_it_printed(self):
        with pytest.raises(RuntimeError, match='exited with 3: compositor said no'):
            _run([sys.executable, '-c',
                  'import sys; print("compositor said no", file=sys.stderr); sys.exit(3)'])


class _FakeKD:
    def __init__(self) -> None:
        self.flooded = False
        self.floods = 0

    def flood_surfaces(self, flooded: bool) -> dict:
        self.flooded = flooded
        self.floods += flooded
        return {'color': FLOOD.name(), 'screen': [0, 0, 400, 200], 'surfaces': []}


def _writes(image: QImage, then_fails: bool = False):
    def capture(path: str) -> None:
        image.save(path)
        if then_fails:
            raise RuntimeError('grim exited with 1: write failed')
    return capture


@pytest.fixture
def probe_in(tmp_path, monkeypatch):
    monkeypatch.setattr('tests.behavioral.harness.screen_probe._FLOOD_SETTLE_S', 0)
    report.reset()
    kd = _FakeKD()

    def build(capture) -> ScreenProbe:
        return ScreenProbe(kd, capture, str(tmp_path / 'artifacts'))
    yield build, kd, tmp_path / 'artifacts'
    report.reset()


class TestScreenProbe:
    def test_a_flooded_screen_passes_and_keeps_no_capture(self, probe_in):
        build, kd, artifacts = probe_in
        probe = build(_writes(_screen()))
        probe.expect_kd_alone('on the Home view')
        assert report.results[-1][1] == 'PASS'
        assert list(artifacts.iterdir()) == []
        assert not kd.flooded

    def test_something_on_top_fails_and_keeps_the_capture(self, probe_in):
        build, _, artifacts = probe_in
        image = _screen()
        _paint(image, QRect(0, 0, 400, 20), QColor(30, 30, 30))
        build(_writes(image)).expect_kd_alone('on the Home view')
        assert report.results[-1][1] == 'FAIL'
        assert len(list(artifacts.iterdir())) == 1

    def test_a_failing_tool_keeps_what_it_wrote_and_the_flood(self, probe_in):
        build, kd, artifacts = probe_in
        probe = build(_writes(_screen(), then_fails=True))
        with pytest.raises(ScenarioAborted):
            probe.expect_kd_alone('on the Home view')
        step, status, detail = report.results[-1]
        assert (step, status) == ('screen captured', 'FAIL')
        assert 'grim exited with 1: write failed' in detail
        assert 'it still wrote an image' in detail
        assert len(list(artifacts.iterdir())) == 1
        assert probe.history[0]['flood']['color'] == FLOOD.name()
        assert not kd.flooded

    def test_a_surface_that_settles_after_the_first_flood_is_flooded_again(self, probe_in):
        build, kd, artifacts = probe_in
        unsettled = _screen()
        _paint(unsettled, QRect(150, 10, 100, 20), QColor(80, 40, 90))

        def capture(path: str) -> None:
            (unsettled if kd.floods == 1 else _screen()).save(path)
        build(capture).expect_kd_alone('on the Home view')
        assert report.results[-1][1] == 'PASS'
        assert kd.floods == 2
