"""The Desktop coordinator — showing, pausing and resuming the Desktop surface.
Transitions are decided by the domain `DesktopState`."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from domain.shell.desktop_state import DesktopState
from domain.shell.open_overlays import OpenOverlays
from domain.shared.feedback import Cue, Feedback

if TYPE_CHECKING:
    from domain.shell.desktop_view import DesktopView


class Desktop:
    def __init__(
            self,
            state: DesktopState,
            view: "DesktopView",
            feedback: Feedback,
            overlays: OpenOverlays,
            bring_back_foreign_windows: Callable[[], None] = lambda: None,
    ) -> None:
        self._state    = state
        self._view     = view
        self._feedback = feedback
        self._overlays = overlays
        self._bring_back_foreign_windows = bring_back_foreign_windows

    def show_desktop(self) -> None:
        """Bring the bare Desktop forward (leaving any running app behind)."""
        was_paused = self._state.go_to_desktop()
        self._view.take_input()
        self._view.refresh_windows()
        self._view.show_fullscreen()
        if was_paused:
            self._overlays.resume()
        self._view.activate()

    def pause(self) -> None:
        """Minimize the Desktop to the tray, staying ready to resume."""
        self._feedback.play(Cue.EXIT)
        self._state.pause()
        self._overlays.pause()
        self._view.release_input()
        # A real unmap, not drop_below(): a paused (tray) Desktop parked under
        # the DE would obscure the very desktop the user switched to.
        self._view.withdraw_view()
        self._bring_back_foreign_windows()

    def put_away(self) -> None:
        self._state.put_away()
        self._view.withdraw_view()
        self._bring_back_foreign_windows()

    def leave_for_good(self) -> None:
        self._bring_back_foreign_windows()

    def resume(self) -> None:
        """Come back after the controller reconnects, without resetting foreground."""
        was_paused = self._state.resume()
        self._view.take_input()
        self._feedback.play(Cue.START)
        self._view.show_fullscreen()
        if was_paused:
            self._overlays.resume()
        self._view.activate()
