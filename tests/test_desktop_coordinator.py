"""Tests for the Desktop coordinator — show/pause/resume orchestration (no Qt).

Characterizes the exact step sequence (and the paused→restore-overlays gating)
that previously lived inline in the Qt widget's show_desktop/pause/resume.
"""

from unittest.mock import MagicMock

from domain.shell.desktop import Desktop
from domain.shell.desktop_state import DesktopState
from domain.shell.foreground import ForegroundState
from domain.catalog.target import AppTarget


class FakeView:
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        # Any view step records itself by name (take_input, show_fullscreen, …).
        def step(*_a, **_k):
            self.calls.append(name)
        return step


def _make():
    fg = ForegroundState()
    state = DesktopState(fg)
    view = FakeView()
    feedback = MagicMock()
    overlays = MagicMock()
    return Desktop(state, view, feedback, overlays), state, view, feedback, overlays


class TestShowDesktop:
    def test_sequence_when_not_paused(self):
        coord, state, view, _, _ = _make()
        coord.show_desktop()
        assert view.calls == [
            "take_input", "refresh_windows", "show_fullscreen", "activate",
        ]
        assert state.is_idle() is True
        assert state.visible is True

    def test_clears_foreground(self):
        coord, state, _, _, _ = _make()
        state.foreground.set(AppTarget(index=0, app_id="steam", name="Steam"))
        coord.show_desktop()
        assert state.is_idle() is True

    def test_restores_overlays_when_was_paused(self):
        coord, _, _, _, overlays = _make()
        coord.pause()
        overlays.reset_mock()
        coord.show_desktop()
        overlays.resume.assert_called_once_with()


class TestPause:
    def test_sequence(self):
        coord, state, view, feedback, overlays = _make()
        coord.pause()
        assert view.calls == ["release_input", "withdraw_view"]
        overlays.pause.assert_called_once_with()
        assert state.paused is True
        assert state.visible is False
        feedback.play.assert_called_once_with("exit")


class TestResume:
    def test_sequence_when_not_paused(self):
        coord, _, view, feedback, overlays = _make()
        coord.resume()
        assert view.calls == ["take_input", "show_fullscreen", "activate"]
        overlays.resume.assert_not_called()
        feedback.play.assert_called_once_with("start")

    def test_restores_overlays_when_was_paused(self):
        coord, _, view, _, overlays = _make()
        coord.pause()
        view.calls.clear()
        overlays.reset_mock()
        coord.resume()
        assert view.calls == ["take_input", "show_fullscreen", "activate"]
        overlays.resume.assert_called_once_with()

    def test_resume_keeps_foreground(self):
        coord, state, _, _, _ = _make()
        state.foreground.set(AppTarget(index=1, app_id="x", name="X"))
        coord.resume()
        assert state.current == AppTarget(index=1, app_id="x", name="X")   # resume does not clear


class TestBringingTheDesktopWindowsBack:
    def _make(self):
        bring_back = MagicMock()
        coord = Desktop(DesktopState(ForegroundState()), FakeView(), MagicMock(), MagicMock(),
                        bring_back_foreign_windows=bring_back)
        return coord, bring_back

    def test_minimizing_to_the_tray_brings_them_back(self):
        coord, bring_back = self._make()
        coord.pause()
        bring_back.assert_called_once_with()

    def test_putting_kasual_away_brings_them_back(self):
        coord, bring_back = self._make()
        coord.put_away()
        bring_back.assert_called_once_with()

    def test_leaving_for_good_brings_them_back(self):
        coord, bring_back = self._make()
        coord.leave_for_good()
        bring_back.assert_called_once_with()

    def test_showing_the_desktop_leaves_them_away(self):
        coord, bring_back = self._make()
        coord.show_desktop()
        bring_back.assert_not_called()
