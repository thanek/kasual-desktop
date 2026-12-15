"""The Desktop's own state: on screen? paused (minimized-but-ready)? what's in
front? Overlays hidden by a pause are restored only when coming back from one —
:meth:`go_to_desktop` / :meth:`resume` report that."""

from domain.shell.foreground import ForegroundState
from domain.catalog.target import Target


class DesktopState:
    def __init__(self, foreground: ForegroundState | None = None) -> None:
        self._foreground = foreground or ForegroundState()
        self._visible = False
        self._paused  = False
        self._put_away = True

    # ── Queries ──────────────────────────────────────────────────────────────

    @property
    def foreground(self) -> ForegroundState:
        return self._foreground

    @property
    def current(self) -> Target | None:
        return self._foreground.current

    def is_idle(self) -> bool:
        """True when the bare Desktop is in front (nothing launched/open)."""
        return self._foreground.is_idle()

    @property
    def visible(self) -> bool:
        return self._visible

    @property
    def paused(self) -> bool:
        return self._paused

    @property
    def is_put_away(self) -> bool:
        return self._put_away

    # ── Transitions ──────────────────────────────────────────────────────────

    def go_to_desktop(self) -> bool:
        """The bare Desktop comes forward: nothing is in front, we are visible.
        Returns whether paused overlays must be restored (we were paused)."""
        self._foreground.clear()
        return self._become_visible()

    def resume(self) -> bool:
        """Come back after a controller reconnect, foreground untouched.
        Returns whether paused overlays must be restored (we were paused)."""
        return self._become_visible()

    def pause(self) -> None:
        """Minimize the Desktop but stay ready to resume."""
        self._paused = True
        self._visible = False

    def put_away(self) -> None:
        self._put_away = True
        self._visible = False

    def _become_visible(self) -> bool:
        was_paused = self._paused
        self._paused = False
        self._put_away = False
        self._visible = True
        return was_paused
