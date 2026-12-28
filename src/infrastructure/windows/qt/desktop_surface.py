"""Windows surface strategy for the shared Desktop widget.

Windows has no wlr-layer-shell, so instead of a layer-shell surface the Desktop
widget is made its OWN frameless, always-on-top (WS_EX_TOPMOST) top-level window
— the same mechanism the overlays use (see overlay_surfaces.TopmostOverlays).
Because the widget *is* the surface, show/hide/activate/resume all operate on it
directly and uniformly, exactly like the Linux layer-shell path.

Ceding the screen to a launched app keeps the window shown beneath all others, so an
app's plain window has the Desktop around it rather than the Windows one.

It also owns the *reactivation* trigger: when the Desktop is ceded to a
launched app, there is no reliable activation event for a topmost window, so this
strategy polls the foreground window. When the Windows desktop itself
(Progman/WorkerW) or the ceded Desktop comes forward — i.e. the app it ceded focus to has gone — it
fires the reactivate callback, which the Desktop routes to
``AppLifecycle.reactivate_desktop`` (idempotent).

This is the Windows half of the ``DesktopSurface`` seam; the Linux half is
``LayerShellSurface``. Together they let the whole Qt UI stay shared.
"""

import logging
from collections.abc import Callable
from functools import partial

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QWidget

from domain.catalog.app import App
from domain.lifecycle.launch_hide import LaunchHide
from domain.lifecycle.process_manager import ProcessManager
from domain.lifecycle.window_manager import WindowManager
from infrastructure.common.qt.desktop.deferred_hide import DeferredHide
from infrastructure.windows.qt.bottom_pin import BottomPin
from infrastructure.windows.qt.foreground_keeper import ForegroundKeeper
from infrastructure.windows.wm import foreground

logger = logging.getLogger(__name__)

# Foreground window classes that mean "the bare Windows desktop is showing" —
# i.e. nothing the Desktop ceded focus to is in front any more.
_DESKTOP_WIN_CLASSES = frozenset({"Progman", "WorkerW", "Shell_TrayWnd", ""})

_WINDOW_SETTLE_MS = 700
_APP_WINDOW_TIMEOUT_MS = 15_000


class WindowsDesktopSurface:
    """Make the Desktop widget a frameless, topmost, fullscreen window."""

    def __init__(self, keeper: ForegroundKeeper) -> None:
        self._keeper = keeper
        self._widget: QWidget | None = None
        self._restore_timer: QTimer | None = None
        self._on_reactivate: Callable[[], bool] | None = None
        self._bottom = BottomPin()
        self._ceded = False

    @property
    def widget(self) -> QWidget | None:
        return self._widget

    # ── DesktopSurface port ──────────────────────────────────────────────────

    def install(self, widget: QWidget) -> None:
        self._widget = widget
        # Frameless + Qt-managed WS_EX_TOPMOST (the flag survives show(), unlike a
        # raw SetWindowLong which Qt resets). Set before the widget is shown.
        widget.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        widget.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)

    def show_fullscreen(self) -> None:
        self._stop_restore_monitor()
        self._ceded = False
        self._bottom.release()
        self._widget.showFullScreen()
        self._widget.raise_()
        self._keeper.take(self._widget)

    def hide(self) -> None:
        # Plain hide (session disconnect / minimize): stays hidden, no auto-return.
        self._keeper.leave(self._widget)
        self._widget.hide()
        self._ceded = False
        self._bottom.release()

    def drop_below(self) -> None:
        self._keeper.leave(self._widget)
        if self._widget.isVisible():
            self._ceded = True
            self._bottom.pin(int(self._widget.winId()))

    def sink(self, under_windows: bool) -> None:
        pass   # ceding already put the window beneath all others

    def activate(self) -> None:
        self._keeper.take(self._widget)

    def is_visible(self) -> bool:
        return self.is_on_screen() and not self._ceded

    def is_on_screen(self) -> bool:
        return self._widget.isVisible() if self._widget is not None else False

    def is_sunk(self) -> bool:
        return self._ceded

    def on_reactivate(self, callback: Callable[[], bool]) -> None:
        self._on_reactivate = callback

    # ── Launch ───────────────────────────────────────────────────────────────

    def give_way_to_launch(self, leave_the_front: Callable[[], None]) -> None:
        """Take the Desktop and its bars from over a freshly launched app, and
        start watching so the Desktop returns when that app closes (the only restore
        signal for apps with no trackable process, e.g. ms-settings)."""
        leave_the_front()
        QTimer.singleShot(1500, self._start_restore_monitor)

    # ── Foreground monitor ───────────────────────────────────────────────────

    def _start_restore_monitor(self) -> None:
        if self.is_visible() or self._restore_timer is not None:
            return
        self._restore_timer = QTimer(self._widget)
        self._restore_timer.timeout.connect(self._check_foreground)
        self._restore_timer.start(600)

    def _stop_restore_monitor(self) -> None:
        if self._restore_timer is not None:
            self._restore_timer.stop()
            self._restore_timer.deleteLater()
            self._restore_timer = None

    def _check_foreground(self) -> None:
        if self.is_visible():
            self._stop_restore_monitor()
            return
        window = foreground.current_window()
        if self._nothing_but_a_desktop_shows(window) and self._desktop_returned():
            self._stop_restore_monitor()

    def _nothing_but_a_desktop_shows(self, window: int) -> bool:
        if not window or (self._ceded and window == int(self._widget.winId())):
            return True
        return foreground.window_class(window) in _DESKTOP_WIN_CLASSES

    def _desktop_returned(self) -> bool:
        return self._on_reactivate is None or self._on_reactivate()


def another_app_in_front() -> bool:
    window = foreground.current_window()
    return (bool(window) and not foreground.is_ours(window) and foreground.is_on_screen(window)
            and foreground.window_class(window) not in _DESKTOP_WIN_CLASSES)


class WindowsLaunchHide:
    def __init__(self, for_a_store: LaunchHide, for_an_app: LaunchHide) -> None:
        self._for_a_store = for_a_store
        self._for_an_app = for_an_app

    @classmethod
    def build(cls, wm: WindowManager, app_manager: ProcessManager,
              on_cede: Callable[[], None], on_hide: Callable[[], None]) -> "WindowsLaunchHide":
        wait_for_window = partial(DeferredHide, wm, app_manager, on_cede=on_cede,
                                  on_hide=on_hide, settle_ms=_WINDOW_SETTLE_MS)
        return cls(
            for_a_store=wait_for_window(),
            for_an_app=wait_for_window(guard_ms=_APP_WINDOW_TIMEOUT_MS,
                                       unattributed_window_in_front=another_app_in_front))

    @property
    def is_armed(self) -> bool:
        return self._for_a_store.is_armed or self._for_an_app.is_armed

    def arm(self, app: App) -> None:
        self.cancel()
        a_store_opens_it = app.launches_through_steam or app.opens_a_game_without_a_known_window
        (self._for_a_store if a_store_opens_it else self._for_an_app).arm(app)

    def cancel(self) -> None:
        self._for_a_store.cancel()
        self._for_an_app.cancel()
