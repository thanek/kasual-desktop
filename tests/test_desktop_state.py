"""Tests for DesktopState — visibility / paused / foreground transitions (pure)."""

from domain.shell.desktop_state import DesktopState
from domain.shell.foreground import ForegroundState
from domain.catalog.target import AppTarget


class TestInitial:
    def test_starts_hidden_idle_unpaused(self):
        s = DesktopState()
        assert s.visible is False
        assert s.paused is False
        assert s.is_idle() is True


class TestPauseResume:
    def test_pause_hides_and_marks_paused(self):
        s = DesktopState()
        s.go_to_desktop()
        s.pause()
        assert s.visible is False
        assert s.paused is True

    def test_resume_after_pause_restores_overlays(self):
        s = DesktopState()
        s.pause()
        assert s.resume() is True       # was paused → restore overlays
        assert s.visible is True
        assert s.paused is False

    def test_resume_without_pause_does_not_restore(self):
        s = DesktopState()
        assert s.resume() is False      # was not paused


class TestGoToDesktop:
    def test_clears_foreground_and_shows(self):
        fg = ForegroundState()
        fg.set(AppTarget(index=0, app_id="steam", name="Steam"))
        s = DesktopState(fg)
        assert s.is_idle() is False
        s.go_to_desktop()
        assert s.is_idle() is True
        assert s.visible is True

    def test_returns_restore_flag_when_was_paused(self):
        s = DesktopState()
        s.pause()
        assert s.go_to_desktop() is True
        assert s.paused is False


class TestSharedForeground:
    def test_composes_the_injected_foreground(self):
        fg = ForegroundState()
        s = DesktopState(fg)
        fg.set(AppTarget(index=2, app_id="x", name="X"))
        assert s.current == AppTarget(index=2, app_id="x", name="X")   # same instance, one truth


class TestPutAway:
    def test_stays_away_until_first_brought_forward(self):
        s = DesktopState()
        assert s.is_put_away is True
        s.go_to_desktop()
        assert s.is_put_away is False

    def test_put_away_hides_until_resumed(self):
        s = DesktopState()
        s.go_to_desktop()
        s.put_away()
        assert s.visible is False
        assert s.is_put_away is True
        s.resume()
        assert s.is_put_away is False

    def test_a_pause_is_not_putting_away(self):
        s = DesktopState()
        s.go_to_desktop()
        s.pause()
        assert s.is_put_away is False
