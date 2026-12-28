"""KWin D-Bus window management — Wayland-native, KDE Plasma 6.

Plasma 6 has no activeWindow()/activateWindow() in /KWin, so activation, the
window list, and the active window's id are all done via one-shot KWin scripts
(workspace.windowList() / workspace.activeWindow), with results returned over
D-Bus to _WindowListHost's receive() slot.
"""

import json
import logging

from collections.abc import Callable

from PyQt6.QtCore import QObject, QTimer, pyqtSlot
from PyQt6.QtDBus import QDBusConnection

from domain.catalog.window import Window
from infrastructure.kde.kwin_scripts import KWinScripts
from infrastructure.kde.wm.steam_focus import (
    STEAM_CLASS, SteamFocusRecovery, XWaylandSteamFocus,
)
from infrastructure.linux.wm.base import LinuxPollingWindowManager

logger = logging.getLogger(__name__)


def to_window(d: dict) -> Window:
    """Adapt a KWin window-list entry (the dict shape produced by _LIST_SCRIPT)
    to a domain Window. Lives here, beside the script that defines that shape."""
    return Window(
        id=str(d.get('id', '')),
        title=str(d.get('title', '')),
        pid=int(d.get('pid', 0) or 0),
        active=bool(d.get('active', False)),
        fullscreen=bool(d.get('fullscreen', False)),
        covers_screen=bool(d.get('coversScreen', False)),
        desktop_file=d.get('desktopFile', '') or '',
        resource_class=d.get('resourceClass', '') or '',
        in_sight=d.get('minimized') is False,
    )


_WL_SVC   = 'org.consoledesktop.WindowList'
_WL_PATH  = '/WindowList'

_LIST_SCRIPT = """\
(function () {
    var aw = workspace.activeWindow;
    var awId = aw ? String(aw.internalId) : '';
    var ws = workspace.windowList();
    var area = workspace.virtualScreenSize;
    var out = [];
    for (var i = 0; i < ws.length; i++) {
        var w = ws[i];
        if (!w.skipTaskbar && w.normalWindow && !w.desktopWindow && !w.dock) {
            var geo = w.frameGeometry;
            var covers = geo.width >= area.width && geo.height >= area.height;
            out.push({
                id:            String(w.internalId),
                title:         String(w.caption),
                pid:           parseInt(w.pid) || 0,
                active:        String(w.internalId) === awId,
                fullscreen:    Boolean(w.fullscreen),
                coversScreen:  covers,
                desktopFile:   String(w.desktopFileName || ''),
                resourceClass: String(w.resourceClass   || ''),
                minimized:     Boolean(w.minimized)
            });
        }
    }
    callDBus('org.consoledesktop.WindowList', '/WindowList',
             '', 'receive',
             JSON.stringify(out));
})();
"""

_ACT_ON_WANTED_SCRIPT = """\
(function () {{
    var wanted = {wanted};
    var ws = workspace.windowList();
    for (var i = 0; i < ws.length; i++) {{
        var w = ws[i];
        if (wanted.indexOf({key}) !== -1) {{
            {action}
        }}
    }}
}})();
"""

_ACTIVATE = 'w.minimized = false; workspace.activeWindow = w;'
_RAISE_WITHOUT_ACTIVATION_ANIMATION = 'w.minimized = false; workspace.raiseWindow(w);'
_MINIMIZE = 'w.minimized = true;'
_UNMINIMIZE = 'w.minimized = false;'
_CLOSE = 'w.closeWindow();'


def act_on_window(window_id: str, action: str) -> str:
    return _ACT_ON_WANTED_SCRIPT.format(
        wanted=json.dumps([window_id]), key='String(w.internalId)', action=action)


def act_on_processes(pids: set[int], action: str) -> str:
    return _ACT_ON_WANTED_SCRIPT.format(
        wanted=json.dumps(sorted(pids)), key='parseInt(w.pid)', action=action)


# Persistent event hook: poke us over D-Bus whenever the window stack changes, so
# the list refreshes in ~150 ms instead of waiting for the 3 s poll — returning to
# the Desktop as an app's window disappears, and getting out of the way of a splash
# or a launcher (which only shows up as a focus change) as it appears.
_EVENTS_SCRIPT = """\
(function () {
    var poke = function (w) {
        callDBus('org.consoledesktop.WindowList', '/WindowList',
                 '', 'windowsChanged', String(w ? w.pid : 0));
    };
    workspace.windowRemoved.connect(poke);
    workspace.windowAdded.connect(poke);
    workspace.windowActivated.connect(poke);
})();
"""

_EVENTS_PLUGIN = 'consoled_window_events'

_SCRIPT_TIMEOUT_MS = 5_000
_CHANGED_DEBOUNCE_MS = 150


class _WindowListHost(QObject):
    """KWin's callDBus names no interface, so Qt routes its calls here by slot name."""

    def __init__(self, on_list: Callable[[list[dict]], None],
                 on_changed: Callable[[], None]) -> None:
        super().__init__()
        self._on_list = on_list
        self._on_changed = on_changed

        bus = QDBusConnection.sessionBus()
        ok_obj = bus.registerObject(
            _WL_PATH, self,
            QDBusConnection.RegisterOption.ExportAllSlots,
        )
        ok_svc = bus.registerService(_WL_SVC)
        if not ok_obj or not ok_svc:
            logger.error('D-Bus registration failed: obj=%s svc=%s', ok_obj, ok_svc)
        else:
            logger.info('D-Bus WindowList registered (%s %s)', _WL_SVC, _WL_PATH)

    @pyqtSlot(str)
    def receive(self, json_str: str) -> None:
        logger.debug('D-Bus receive: %d chars', len(json_str))
        try:
            data = json.loads(json_str)
        except ValueError as exc:
            logger.warning('WindowList JSON error: %s', exc)
            data = []
        self._on_list(data)

    @pyqtSlot(str)
    def windowsChanged(self, _pid: str) -> None:
        self._on_changed()

    def cleanup(self) -> None:
        bus = QDBusConnection.sessionBus()
        bus.unregisterService(_WL_SVC)
        bus.unregisterObject(_WL_PATH)


class KWinWindowManager(LinuxPollingWindowManager):
    """Operations on whole processes go past the window cache, which leaves out the
    fullscreen and kiosk windows that KWin keeps off the taskbar."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._scripts = KWinScripts()
        self._scripts.start_engine()
        self._host: _WindowListHost | None = None
        self._listing: str | None = None

        self._steam_focus = SteamFocusRecovery(
            self._steam_is_open, XWaylandSteamFocus(), parent=self)

        self._timeout_guard = QTimer(self)
        self._timeout_guard.setSingleShot(True)
        self._timeout_guard.setInterval(_SCRIPT_TIMEOUT_MS)
        self._timeout_guard.timeout.connect(self._give_up_on_the_listing)

        self._changed_debounce = QTimer(self)
        self._changed_debounce.setSingleShot(True)
        self._changed_debounce.setInterval(_CHANGED_DEBOUNCE_MS)
        self._changed_debounce.timeout.connect(self._request_list_refresh)

    def start_periodic_refresh(self, interval_ms: int = 3000) -> None:
        self._ensure_host()
        self._scripts.replace(_EVENTS_PLUGIN, _EVENTS_SCRIPT)
        super().start_periodic_refresh(interval_ms)

    def bring_cache_up_to_date(self) -> None:
        # KWin pushes every window-stack change, so the cache already follows it.
        self._request_list_refresh()

    def activate_window(self, window_id: str) -> None:
        self._scripts.run_once(act_on_window(window_id, _ACTIVATE), 'activate')

    def put_away_window(self, window_id: str) -> None:
        self._scripts.run_once(act_on_window(window_id, _MINIMIZE), 'minimize')

    def bring_back_window(self, window_id: str) -> None:
        self._scripts.run_once(act_on_window(window_id, _UNMINIMIZE), 'unminimize')

    def close_window(self, window_id: str) -> None:
        self._scripts.run_once(act_on_window(window_id, _CLOSE), 'close')

    def minimize_windows_for_pids(self, pids: set[int]) -> None:
        self._act_on_process_trees(pids, _MINIMIZE, 'minimize_pids')

    def activate_windows_for_pids(self, pids: set[int]) -> None:
        self._act_on_process_trees(pids, _ACTIVATE, 'activate_pids')

    def _act_on_process_trees(self, pids: set[int], action: str, tag: str) -> None:
        owned = self._owned_pids(pids)
        if owned:
            self._scripts.run_once(act_on_processes(owned, action), tag)

    def screen_given_to_app(self) -> None:
        self._steam_focus.start()

    def keyboard_lent_to_menu(self) -> None:
        self._steam_focus.stop()

    def keyboard_back_from_menu(self) -> None:
        self._steam_focus.start()

    def _steam_is_open(self) -> bool:
        return any(window.resource_class.lower() == STEAM_CLASS for window in self.cached_windows())

    def raise_self(self) -> None:
        self._steam_focus.stop()
        self._scripts.run_once(
            act_on_processes({self._our_pid}, _RAISE_WITHOUT_ACTIVATION_ANIMATION), 'raise_self')

    def close(self) -> None:
        super().close()
        self._changed_debounce.stop()
        self._timeout_guard.stop()
        self._steam_focus.stop()
        self._scripts.unload_all()
        if self._host is not None:
            self._host.cleanup()
            self._host = None

    def _ensure_host(self) -> None:
        if self._host is None:
            self._host = _WindowListHost(self._on_list, self._changed_debounce.start)

    def _request_list_refresh(self) -> None:
        if self._listing is not None:
            return
        self._ensure_host()
        self._listing = self._scripts.start(_LIST_SCRIPT, 'list')
        if self._listing is not None:
            self._timeout_guard.start()

    def _on_list(self, listed: list[dict]) -> None:
        if self._listing is None:
            return
        self._end_the_listing()
        windows = [to_window(entry) for entry in listed]
        self._publish([window for window in windows if window.pid != self._our_pid])

    def _give_up_on_the_listing(self) -> None:
        logger.warning('Timeout (%dms): KWin script did not respond – resetting',
                       _SCRIPT_TIMEOUT_MS)
        self._end_the_listing()

    def _end_the_listing(self) -> None:
        self._timeout_guard.stop()
        listing, self._listing = self._listing, None
        if listing is not None:
            self._scripts.unload(listing)
