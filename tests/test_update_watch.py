from types import SimpleNamespace

import pytest

from domain.updates.release_number import is_newer
from domain.updates.watch import CHECK_STAYS_FRESH_S, FIRST_LOOK_AFTER_MS, UpdateStatus, UpdateWatch


class FakeMemory:
    def __init__(self, enabled=True):
        self._enabled, self._checked_at, self._latest, self._announced = enabled, None, None, None

    def is_enabled(self):
        return self._enabled

    def set_enabled(self, enabled):
        self._enabled = enabled

    def checked_at(self):
        return self._checked_at

    def latest(self):
        return self._latest

    def remember_check(self, at, latest):
        self._checked_at, self._latest = at, latest

    def announced(self):
        return self._announced

    def set_announced(self, version):
        self._announced = version


class FakeLookup:
    def __init__(self):
        self._look_up = None
        self.started = 0

    @property
    def is_running(self):
        return self._look_up is not None

    def start(self, look_up, then):
        self._look_up, self._then = look_up, then
        self.started += 1

    def finish(self):
        look_up, self._look_up = self._look_up, None
        self._then(look_up())


class FakeScheduler:
    def __init__(self):
        self.waiting = []

    def call_later(self, delay_ms, callback):
        self.waiting.append((delay_ms, callback))

    def pass_time(self):
        waiting, self.waiting = self.waiting, []
        for _delay, callback in waiting:
            callback()


def build(installed="1.5.0", latest="1.5.0", memory=None, looks_by_itself=True):
    feed = SimpleNamespace(latest_version=lambda: feed.latest, latest=latest)
    made = SimpleNamespace(feed=feed, memory=memory or FakeMemory(), lookup=FakeLookup(),
                           scheduler=FakeScheduler(), now=1_000_000.0, told=[])
    made.watch = UpdateWatch(installed, feed, made.memory, made.lookup, made.scheduler, lambda: made.now,
                             looks_by_itself)
    made.watch.on_new_version(made.told.append)
    return made


def _looked(made):
    made.scheduler.pass_time()
    if made.lookup.is_running:
        made.lookup.finish()
    return made


@pytest.mark.parametrize("version, installed, newer", [
    ("1.6.0", "1.5.0", True), ("1.10.0", "1.9.0", True), ("2.0.0", "1.9.9", True),
    ("1.5.0", "1.5.0", False), ("1.4.9", "1.5.0", False),
    ("1.5.0", "1.5.0-80-gf3f3aa0 DEV", False), ("1.6.0", "1.5.0-80-gf3f3aa0 DEV", True),
    ("nightly", "1.5.0", False), ("1.6.0", "unknown", False)])
def test_which_release_is_newer(version, installed, newer):
    assert is_newer(version, than=installed) is newer


class TestLookingByItself:
    def test_looks_a_moment_after_the_start_and_tells_about_a_new_version(self):
        made = build(latest="1.6.0")
        made.watch.start()
        assert (made.lookup.started, made.scheduler.waiting[0][0]) == (0, FIRST_LOOK_AFTER_MS)
        assert _looked(made).told == ["1.6.0"]

    def test_looks_again_only_after_a_day(self):
        made = build()
        made.watch.start()
        _looked(_looked(made))
        assert made.lookup.started == 1
        made.now += CHECK_STAYS_FRESH_S
        assert _looked(made).lookup.started == 2

    def test_a_restart_does_not_look_again_the_same_day(self):
        first = build()
        first.watch.start()
        _looked(first)
        second = build(memory=first.memory)
        second.watch.start()
        assert _looked(second).lookup.started == 0

    def test_each_version_is_told_about_once(self):
        first = build(latest="1.6.0")
        first.watch.start()
        _looked(first)
        second = build(latest="1.6.0", memory=first.memory)
        second.now += CHECK_STAYS_FRESH_S
        second.watch.start()
        assert _looked(second).told == []
        second.feed.latest = "1.7.0"
        second.now += CHECK_STAYS_FRESH_S
        assert _looked(second).told == ["1.7.0"]

    def test_a_failure_stays_quiet_and_is_tried_again_at_the_next_occasion(self):
        made = build(latest=None)
        made.watch.start()
        _looked(made)
        assert (made.told, made.watch.status) == ([], UpdateStatus.NOT_CHECKED)
        made.feed.latest = "1.6.0"
        assert _looked(made).told == ["1.6.0"]

    def test_turned_off_it_never_looks_and_turned_on_it_looks_at_once(self):
        made = build(memory=FakeMemory(enabled=False))
        made.watch.start()
        assert _looked(made).lookup.started == 0
        made.watch.set_enabled(True)
        assert made.lookup.started == 1

    def test_a_copy_run_from_sources_looks_only_when_asked(self):
        made = build(looks_by_itself=False)
        made.watch.start()
        made.watch.set_enabled(True)
        assert (made.scheduler.waiting, made.lookup.started) == ([], 0)
        made.watch.check_now()
        assert made.lookup.started == 1

    def test_stopped_it_looks_no_more(self):
        made = build()
        made.watch.start()
        made.watch.stop()
        assert _looked(made).lookup.started == 0


class TestCheckingNow:
    @pytest.mark.parametrize("latest, status", [
        ("1.6.0", UpdateStatus.AVAILABLE), ("1.5.0", UpdateStatus.LATEST),
        (None, UpdateStatus.FAILED), ("nightly", UpdateStatus.FAILED)])
    def test_goes_from_checking_to_the_answer(self, latest, status):
        made, seen = build(latest=latest), []
        made.watch.on_changed(seen.append)
        made.watch.check_now()
        made.lookup.finish()
        assert seen == [UpdateStatus.CHECKING, status]

    def test_what_the_user_has_just_read_is_not_told_again(self):
        made = build(latest="1.6.0")
        made.watch.check_now()
        made.lookup.finish()
        made.now += CHECK_STAYS_FRESH_S
        made.watch.start()
        assert _looked(made).told == []

    def test_a_second_press_does_not_start_a_second_look(self):
        made = build()
        made.watch.check_now()
        made.watch.check_now()
        assert made.lookup.started == 1


def test_an_installed_update_is_no_longer_offered():
    before = build(latest="1.6.0")
    before.watch.check_now()
    before.lookup.finish()
    after = build(installed="1.6.0", memory=before.memory)
    assert (after.watch.available, after.watch.status) == (None, UpdateStatus.LATEST)
