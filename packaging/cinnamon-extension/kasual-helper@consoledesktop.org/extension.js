const Cinnamon = imports.gi.Cinnamon;
const Gio = imports.gi.Gio;
const GLib = imports.gi.GLib;
const Meta = imports.gi.Meta;
const Main = imports.ui.main;

const TAG = '[kasual-helper]';

const BUS_NAME = 'org.consoledesktop.CinnamonHelper';
const OBJECT_PATH = '/org/consoledesktop/CinnamonHelper';
const KASUAL_DESKTOP_NAME = 'org.consoledesktop.KasualDesktop';
const NAME_OWNED_WHILE_THE_IDLE_POINTER_HIDES = 'org.consoledesktop.KasualIdlePointer';

const POINTER_POLL_MS = 100;
const POINTER_IDLE_MS = 1000;
const US_PER_MS = 1000;

const IFACE = `
<node>
  <interface name="org.consoledesktop.CinnamonHelper">
    <method name="Ping">
      <arg type="s" direction="out" name="json"/>
    </method>
    <method name="ListWindows">
      <arg type="s" direction="out" name="json"/>
    </method>
    <method name="ActivateWindow">
      <arg type="s" direction="in" name="id"/>
    </method>
    <method name="CloseWindow">
      <arg type="s" direction="in" name="id"/>
    </method>
    <method name="MinimizeWindowsForPids">
      <arg type="s" direction="in" name="pidsJson"/>
    </method>
    <method name="MinimizeWindow">
      <arg type="s" direction="in" name="id"/>
    </method>
    <method name="UnminimizeWindow">
      <arg type="s" direction="in" name="id"/>
    </method>
    <method name="PointerState">
      <arg type="s" direction="out" name="json"/>
    </method>
    <method name="Banners">
      <arg type="s" direction="out" name="json"/>
    </method>
    <method name="Panels">
      <arg type="s" direction="out" name="json"/>
    </method>
    <method name="WatchWindows">
      <arg type="b" direction="in" name="enable"/>
    </method>
    <signal name="WindowsChanged">
      <arg type="s" name="reason"/>
      <arg type="s" name="json"/>
    </signal>
  </interface>
</node>`;

function activationTime() {
    return global.display.get_current_time_roundtrip();
}

function mappedWindows() {
    return global.get_window_actors()
        .map(a => a.meta_window)
        .filter(w => w);
}

function isOrdinary(win) {
    return win.get_window_type() === Meta.WindowType.NORMAL && !win.is_skip_taskbar();
}

function appIdOf(win) {
    const app = Cinnamon.WindowTracker.get_default().get_window_app(win);
    return app ? app.get_id() || '' : '';
}

function primaryMonitorArea() {
    return global.display.get_monitor_geometry(global.display.get_primary_monitor());
}

function windowRecord(win, area) {
    const geo = win.get_frame_rect();
    return {
        id: String(win.get_id()),
        title: win.get_title() || '',
        app_id: win.get_wm_class() || '',
        pid: win.get_pid(),
        focused: win.has_focus(),
        fullscreen: win.is_fullscreen(),
        covers_screen: geo.width >= area.width && geo.height >= area.height,
        minimized: win.minimized,
        desktop_file: appIdOf(win),
        layer: win.get_layer(),
        above: win.is_above(),
        geometry: [geo.x, geo.y, geo.width, geo.height],
    };
}

function listedWindow(win) {
    return {
        id: String(win.get_id()),
        title: win.get_title() || '',
        pid: win.get_pid(),
        wm_class: win.get_wm_class() || '',
        desktop_file: appIdOf(win),
        active: win.has_focus(),
        fullscreen: win.is_fullscreen(),
        minimized: win.minimized,
    };
}

function nowMs() {
    return GLib.get_monotonic_time() / US_PER_MS;
}

function hidingWouldUnfocusAnX11Window() {
    const focused = global.display.focus_window;
    return focused !== null && focused.get_client_type() === Meta.WindowClientType.X11;
}

class IdlePointerHider {
    constructor() {
        this._tracker = null;
        this._idleMonitor = null;
        this._pollId = 0;
        this._hidden = false;
        this._polledAt = 0;
        this._activeSince = 0;
    }

    start() {
        if (this._tracker)
            return;
        this._tracker = Meta.CursorTracker.get_for_display(global.display);
        this._idleMonitor = Meta.IdleMonitor.get_core();
        this._polledAt = nowMs();
        this._activeSince = this._polledAt;
        this._pollId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, POINTER_POLL_MS, () => {
            this._poll();
            return GLib.SOURCE_CONTINUE;
        });
    }

    stop() {
        if (!this._tracker)
            return;
        GLib.source_remove(this._pollId);
        this._pollId = 0;
        this._reveal();
        this._tracker = null;
        this._idleMonitor = null;
    }

    _poll() {
        const now = nowMs();
        if (this._userActedSincePoll(now) || hidingWouldUnfocusAnX11Window()) {
            this._activeSince = now;
            this._reveal();
        } else if (!this._hidden && now - this._activeSince >= POINTER_IDLE_MS) {
            this._tracker.set_pointer_visible(false);
            this._hidden = true;
        }
        this._polledAt = now;
    }

    _userActedSincePoll(now) {
        return this._idleMonitor.get_idletime() < now - this._polledAt;
    }

    _reveal() {
        if (!this._hidden)
            return;
        this._tracker.set_pointer_visible(true);
        this._hidden = false;
    }
}

function coversTheMonitor(win, area) {
    const rect = win.get_frame_rect();
    return rect.x <= area.x && rect.y <= area.y
        && rect.x + rect.width >= area.x + area.width
        && rect.y + rect.height >= area.y + area.height;
}

const LAYER_SURFACE_TYPES = [Meta.WindowType.DOCK, Meta.WindowType.DESKTOP];

class KasualDesktopProcess {
    constructor(onChange) {
        this._owner = null;
        this._pid = null;
        this._onChange = onChange;
        this._watchId = Gio.bus_watch_name_on_connection(
            Gio.DBus.session, KASUAL_DESKTOP_NAME, Gio.BusNameWatcherFlags.NONE,
            (_bus, _name, owner) => this._ask(owner),
            () => this._settle(null, null));
    }

    destroy() {
        Gio.bus_unwatch_name(this._watchId);
        this._owner = null;
        this._onChange = () => {};
    }

    owns(win) {
        return this._pid !== null && win.get_pid() === this._pid;
    }

    _ask(owner) {
        this._owner = owner;
        Gio.DBus.session.call(
            'org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
            'GetConnectionUnixProcessID', new GLib.Variant('(s)', [owner]),
            new GLib.VariantType('(u)'), Gio.DBusCallFlags.NONE, -1, null,
            (bus, result) => {
                try {
                    const [pid] = bus.call_finish(result).deep_unpack();
                    if (this._owner === owner)
                        this._settle(owner, pid);
                } catch (e) {
                    global.logError(`${TAG} no pid of ${owner}: ${e}`);
                }
            });
    }

    _settle(owner, pid) {
        this._owner = owner;
        this._pid = pid;
        this._onChange();
    }
}

class PanelHider {
    constructor() {
        this._kasualDesktop = new KasualDesktopProcess(() => this._schedule());
        this._hidden = false;
        this._pendingId = 0;
        this._gone = new WeakSet();
        this._windowSignals = new Map();
        this._restackedId = global.display.connect('restacked', () => this._schedule());
        this._windowCreatedId = global.display.connect(
            'window-created', (_display, win) => this._track(win));
        for (const actor of global.get_window_actors())
            this._track(actor.meta_window);
        this._schedule();
    }

    destroy() {
        this._kasualDesktop.destroy();
        global.display.disconnect(this._restackedId);
        global.display.disconnect(this._windowCreatedId);
        for (const [win, ids] of this._windowSignals)
            for (const id of ids)
                win.disconnect(id);
        this._windowSignals.clear();
        if (this._pendingId)
            GLib.source_remove(this._pendingId);
        this._show(true);
    }

    _track(win) {
        if (this._windowSignals.has(win))
            return;
        this._windowSignals.set(win, [
            win.connect('size-changed', () => this._schedule()),
            win.connect('position-changed', () => this._schedule()),
            win.connect('notify::minimized', () => this._schedule()),
            win.connect('unmanaged', () => this._forget(win)),
        ]);
        this._schedule();
    }

    _forget(win) {
        this._gone.add(win);
        for (const id of this._windowSignals.get(win) || [])
            win.disconnect(id);
        this._windowSignals.delete(win);
        this._schedule();
    }

    _schedule() {
        if (this._pendingId)
            return;
        this._pendingId = GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE, () => {
            this._pendingId = 0;
            this._show(!this._kasualDesktopFillsTheScreen());
            return GLib.SOURCE_REMOVE;
        });
    }

    _kasualDesktopFillsTheScreen() {
        const area = primaryMonitorArea();
        const onTop = global.get_window_actors()
            .map(actor => actor.meta_window)
            .filter(win => !this._gone.has(win) && !win.minimized
                && win.showing_on_its_workspace() && coversTheMonitor(win, area))
            .pop();
        return onTop !== undefined && this._kasualDesktop.owns(onTop)
            && LAYER_SURFACE_TYPES.includes(onTop.get_window_type());
    }

    get hidden() {
        return this._hidden;
    }

    _show(shown) {
        if (this._hidden === !shown)
            return;
        this._hidden = !shown;
        if (shown)
            Main.panelManager.enablePanels();
        else
            Main.panelManager.disablePanels();
    }
}

function parsedPids(pidsJson) {
    try {
        return new Set(JSON.parse(pidsJson));
    } catch (e) {
        global.logError(`${TAG} bad pid list ${pidsJson}: ${e}`);
        return new Set();
    }
}

class Helper {
    constructor() {
        this._windowWatch = false;
        this._windowSignals = new Map();
        this._unmanaged = new WeakSet();
        this._idlePointer = new IdlePointerHider();
        this._panels = new PanelHider();
        this._dbus = Gio.DBusExportedObject.wrapJSObject(IFACE, this);
        this._dbus.export(Gio.DBus.session, OBJECT_PATH);
        this._ownerId = Gio.bus_own_name_on_connection(
            Gio.DBus.session, BUS_NAME, Gio.BusNameOwnerFlags.NONE, null, null);
        this._windowCreatedId = global.display.connect(
            'window-created', (_display, win) => this._trackWindow(win));
        this._focusId = global.display.connect(
            'notify::focus-window', () => this._emitWindows('activated'));
        for (const win of mappedWindows())
            this._trackWindow(win);
        this._idlePointerWatchId = Gio.bus_watch_name_on_connection(
            Gio.DBus.session, NAME_OWNED_WHILE_THE_IDLE_POINTER_HIDES,
            Gio.BusNameWatcherFlags.NONE,
            () => this._idlePointer.start(),
            () => this._idlePointer.stop());
        global.log(`${TAG} exported ${BUS_NAME}`);
    }

    destroy() {
        Gio.bus_unwatch_name(this._idlePointerWatchId);
        this._idlePointer.stop();
        this._panels.destroy();
        global.display.disconnect(this._windowCreatedId);
        global.display.disconnect(this._focusId);
        for (const [win, ids] of this._windowSignals)
            for (const id of ids)
                win.disconnect(id);
        this._windowSignals.clear();
        this._dbus.unexport();
        Gio.bus_unown_name(this._ownerId);
        global.log(`${TAG} destroyed`);
    }

    _trackWindow(win) {
        if (this._windowSignals.has(win))
            return;
        this._windowSignals.set(win, [
            win.connect('notify::wm-class', () => this._emitWindows('class')),
            win.connect('notify::fullscreen', () => this._emitWindows('fullscreen')),
            win.connect('notify::minimized', () => this._emitWindows('minimized')),
            win.connect('unmanaged', () => this._forgetWindow(win)),
        ]);
        this._emitWindows('added');
    }

    _forgetWindow(win) {
        this._unmanaged.add(win);
        for (const id of this._windowSignals.get(win) || [])
            win.disconnect(id);
        this._windowSignals.delete(win);
        this._emitWindows('removed');
    }

    _emitWindows(reason) {
        if (!this._windowWatch)
            return;
        const area = primaryMonitorArea();
        const stack = global.display.sort_windows_by_stacking(this._liveWindows())
            .map(w => windowRecord(w, area));
        this._dbus.emit_signal('WindowsChanged',
            new GLib.Variant('(ss)', [reason, JSON.stringify(stack)]));
    }

    _liveWindows() {
        return mappedWindows().filter(w => !this._unmanaged.has(w));
    }

    _ordinaryWindows() {
        return this._liveWindows().filter(isOrdinary);
    }

    _byId(id) {
        return this._ordinaryWindows().find(w => String(w.get_id()) === id) || null;
    }

    Ping() {
        return JSON.stringify({helper: 'cinnamon'});
    }

    ListWindows() {
        return JSON.stringify(this._ordinaryWindows().map(listedWindow));
    }

    ActivateWindow(id) {
        const win = this._byId(id);
        if (!win)
            return;
        const time = activationTime();
        win.unminimize();
        if (win.has_focus())
            global.display.unset_input_focus(time);
        win.activate(time);
    }

    CloseWindow(id) {
        const win = this._byId(id);
        if (win)
            win.delete(activationTime());
    }

    MinimizeWindowsForPids(pidsJson) {
        const pids = parsedPids(pidsJson);
        for (const win of this._ordinaryWindows())
            if (pids.has(win.get_pid()))
                win.minimize();
    }

    MinimizeWindow(id) {
        const win = this._byId(id);
        if (win)
            win.minimize();
    }

    UnminimizeWindow(id) {
        const win = this._byId(id);
        if (win)
            win.unminimize();
    }

    PointerState() {
        const tracker = Meta.CursorTracker.get_for_display(global.display);
        const [x, y] = global.get_pointer();
        const [stageWidth, stageHeight] = global.stage.get_size();
        const monitor = primaryMonitorArea();
        return JSON.stringify({
            drawn: tracker.get_pointer_visible() && tracker.get_sprite() !== null,
            at: [x, y],
            stage: [stageWidth, stageHeight],
            kasual_monitor: [monitor.x, monitor.y, monitor.width, monitor.height],
        });
    }

    Panels() {
        return JSON.stringify({hidden: this._panels.hidden});
    }

    Banners() {
        const tray = Main.messageTray;
        return JSON.stringify({
            shown: tray._notification ? tray._notification.title : null,
            queued: tray._notificationQueue.map(n => n.title),
        });
    }

    WatchWindows(enable) {
        this._windowWatch = enable;
        if (enable)
            this._emitWindows('init');
    }
}

let helper = null;

function init(_metadata) {
}

function enable() {
    helper = new Helper();
}

function disable() {
    if (helper)
        helper.destroy();
    helper = null;
}
