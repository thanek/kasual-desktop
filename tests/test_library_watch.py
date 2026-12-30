import threading

import pytest

from infrastructure.common.qt.desktop.library_watch import LibraryWatch


@pytest.fixture
def watching(qtbot):
    watches = []

    def start(scan, on_scanned):
        watch = LibraryWatch(scan, on_scanned, interval_ms=5)
        watches.append(watch)
        watch.play()
        return watch

    yield start
    for watch in watches:
        watch.pause()


def test_the_libraries_are_scanned_again_and_again_off_the_gui_thread(qtbot, watching):
    scanned_on = []
    watching(threading.get_ident, scanned_on.append)
    qtbot.waitUntil(lambda: len(scanned_on) >= 2)
    assert threading.get_ident() not in scanned_on


def test_a_paused_watch_drops_the_scan_under_way(qtbot, watching):
    started, release, shown = threading.Event(), threading.Event(), []

    def scan():
        started.set()
        release.wait(5)
        return ["stale"]

    watch = watching(scan, shown.append)
    qtbot.waitUntil(started.is_set)
    watch.pause()
    release.set()
    qtbot.wait(50)
    assert shown == []


def test_a_failed_scan_leaves_the_shelves_alone_and_the_next_one_counts(qtbot, watching):
    scans, shown = [], []

    def scan():
        scans.append(1)
        if len(scans) == 1:
            raise OSError
        return ["fresh"]

    watching(scan, shown.append)
    qtbot.waitUntil(lambda: bool(shown))
    assert shown[0] == ["fresh"]
