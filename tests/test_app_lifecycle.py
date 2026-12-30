"""Tests for AppLifecycle — the launch / restore / close / exit coordinator
extracted from the Desktop (E2 of the refactoring roadmap).

Pure orchestration over injected fakes (DesktopView, Scheduler, Feedback,
Prompts) and mocked infra; no QWidget, no Qt event loop. The Scheduler fake just
records deferrals without firing them, matching production's singleShot timing
(callbacks never run mid-test).
"""

from types import SimpleNamespace
from dataclasses import replace
from unittest.mock import ANY, MagicMock

import pytest

from domain.input.vocabulary import GlobalTrigger, Trigger
from domain.lifecycle.app_lifecycle import AppLifecycle, _FORWARDER_CEDE_GRACE_MS
from domain.lifecycle.foreground_inspector import ForegroundInspector
from domain.lifecycle.launch_transitions import LaunchTransitions
from domain.catalog.app import App
from domain.catalog.game_store import LUTRIS
from domain.catalog.catalog import AppCatalog
from domain.catalog.live_catalog import LiveCatalog
from domain.shell.foreground import ForegroundState
from domain.catalog.target import AppTarget, WindowTarget
from domain.catalog.window import Window
from domain.catalog.window_rules import ProcessTree


class FakeScheduler:
    """Records call_later deferrals without running the callbacks."""

    def __init__(self):
        self.calls: list[tuple[int, object]] = []

    def call_later(self, delay_ms: int, callback) -> None:
        self.calls.append((delay_ms, callback))


class FakePrompts:
    """Returns plain strings echoing the argument (no Qt translation)."""

    def close_confirm(self, name: str) -> str:
        return f"close? {name}"

    def launch_failed(self, error: str) -> str:
        return f"failed: {error}"


class FakeView:
    """In-memory DesktopView: tracks visibility and records dialog/error calls."""

    def __init__(self, visible: bool = False):
        self._visible = visible
        self.shown = 0
        self.activated = 0
        self.hidden = 0
        self.withdrawn = 0
        self.dialog_closed = 0
        self.errors: list[str] = []
        self.confirm: tuple | None = None

    def is_visible(self) -> bool:
        return self._visible

    def show_fullscreen(self) -> None:
        self._visible = True
        self.shown += 1

    def activate(self) -> None:
        self.activated += 1

    def hide_view(self) -> None:
        self._visible = False
        self.hidden += 1

    def withdraw_view(self) -> None:
        self._visible = False
        self.withdrawn += 1

    def close_active_dialog(self) -> None:
        self.dialog_closed += 1

    def show_error(self, message: str) -> None:
        self.errors.append(message)

    def show_confirm(self, question, on_confirmed, on_cancelled=None) -> None:
        self.confirm = (question, on_confirmed, on_cancelled)


def _app(command="prog", trigger=GlobalTrigger.NOT_CHOSEN, id="app0"):
    return App(name="App", command=command, id=id, recall_menu_trigger=trigger)


def _steam_game_app(appid="292030", trigger=GlobalTrigger.NOT_CHOSEN, id="witcher3"):
    """A `steam steam://rungameid/<id>` tile — its window identity is
    steam_app_<id>, while its tracked process is the shared Steam client."""
    return App(name="Witcher 3", command="steam", id=id,
               args=(f"steam://rungameid/{appid}",), recall_menu_trigger=trigger)


def _heroic_game_app():
    return App(name="Styx", command="heroic", id="styx",
               args=("--no-gui", "heroic://launch?appName=styx&runner=legendary"))


def _lutris_game_app():
    return App(name="Gothic", command="lutris", id="gothic", args=("lutris:rungameid/1",))


def _make(apps=None, visible=False, is_game_pid=None, paused=False, launch_env=None,
          launch_refusal=None, processes=ProcessTree()):
    view = FakeView(visible=visible)
    gamepad = MagicMock()
    gamepad.top_handler.return_value = None
    wm = MagicMock()
    app_manager = MagicMock()
    app_manager.terminates_without_warning = False
    apps = LiveCatalog(AppCatalog(tuple(apps if apps is not None else [_app()])))
    foreground = ForegroundState()
    deferred_hide = MagicMock()
    deferred_show = MagicMock()
    deferred_show.has_seen_window = False   # as a launch arms it: nothing drawn yet
    cede_depth = MagicMock()
    tilebar = MagicMock()
    tilebar.is_closing.return_value = False
    pad = object()  # sentinel pad-handler identity
    scheduler = FakeScheduler()
    feedback = MagicMock()
    prompts = FakePrompts()
    # Default: no open windows, so current_app() never overrides the foreground
    # unless a test sets cached_windows explicitly.
    wm.cached_windows.return_value = []
    inspector = ForegroundInspector(
        foreground=foreground,
        window_manager=wm,
        apps=apps,
        app_manager=app_manager,
        is_game_pid=is_game_pid if is_game_pid is not None else (lambda _: False),
    )
    lc = AppLifecycle(
        view=view,
        gamepad=gamepad,
        window_manager=wm,
        app_manager=app_manager,
        apps=apps,
        foreground=foreground,
        transitions=LaunchTransitions(
            hide=deferred_hide, show=deferred_show, cede_depth=cede_depth),
        tilebar=tilebar,
        pad_handler=pad,
        scheduler=scheduler,
        feedback=feedback,
        prompts=prompts,
        inspector=inspector,
        is_paused=lambda: paused,
        launch_env=launch_env if launch_env is not None else (lambda _app: {}),
        launch_refusal=launch_refusal if launch_refusal is not None else (lambda _app: None),
        processes=processes,
    )
    return SimpleNamespace(
        lc=lc, view=view, gamepad=gamepad, wm=wm, am=app_manager,
        apps=apps, fg=foreground, dh=deferred_hide, ds=deferred_show, cd=cede_depth,
        tilebar=tilebar, pad=pad,
        scheduler=scheduler, feedback=feedback, prompts=prompts,
    )


# ── current_app ─────────────────────────────────────────────────────────────

class TestCurrentApp:
    def test_idle_is_none(self):
        c = _make()
        assert c.lc.current_app() is None

    def test_plain_app_returned_when_no_spawned_window(self):
        c = _make()
        target = AppTarget(index=0, app_id="app0", name="App")
        c.fg.set(target)
        c.am.running_pid.return_value = 100
        c.wm.cached_windows.return_value = []
        assert c.lc.current_app() == target

    def test_a_window_steam_put_there_is_reported_instead(self):
        """Steam is the foreground tile and the game is in its own window: BTN_MODE
        should target the game, inheriting Steam's recall trigger."""
        c = _make(apps=[_app(command="steam", trigger=Trigger.HOME_HOLD)])
        c.fg.set(AppTarget(index=0, app_id="app0", name="Steam"))
        c.wm.cached_windows.return_value = [
            Window(id="g1", title="Witcher 3", pid=200, active=True, fullscreen=True,
                   resource_class="steam_app_292030"),
            Window(id="s1", title="Steam", pid=100, active=False,
                   resource_class="steam"),
        ]
        result = c.lc.current_app()
        assert result == WindowTarget(
            window_id="g1", name="Witcher 3", trigger=Trigger.HOME_HOLD, pid=200
        )

    def test_a_pinned_game_under_steam_is_still_the_target(self):
        """The player has a tile for the game *and* started it from Big Picture: the
        window matches that other tile, but Steam is what is in front of the menu."""
        c = _make(apps=[_app(command="steam", trigger=Trigger.HOME_HOLD),
                        _steam_game_app(appid="379430", id="kcd")])
        c.fg.set(AppTarget(index=0, app_id="app0", name="Steam"))
        c.wm.cached_windows.return_value = [
            Window(id="g1", title="Kingdom Come", pid=200, active=True,
                   fullscreen=True, resource_class="steam_app_379430"),
        ]
        assert c.lc.current_app() == WindowTarget(
            window_id="g1", name="Kingdom Come", trigger=Trigger.HOME_HOLD, pid=200
        )

    def test_own_window_active_keeps_app_target(self):
        """Steam's own window is active → it matches the Steam tile, no override."""
        c = _make(apps=[_app(command="steam")])
        target = AppTarget(index=0, app_id="app0", name="Steam")
        c.fg.set(target)
        c.wm.cached_windows.return_value = [
            Window(id="s1", title="Steam", pid=100, active=True,
                   resource_class="steam"),
        ]
        assert c.lc.current_app() == target

    def test_no_active_window_keeps_app_target(self):
        c = _make(apps=[_app(command="steam")])
        target = AppTarget(index=0, app_id="app0", name="Steam")
        c.fg.set(target)
        c.wm.cached_windows.return_value = [
            Window(id="s1", title="Steam", pid=100, active=False,
                   resource_class="steam"),
        ]
        assert c.lc.current_app() == target

    def test_window_target_foreground_passes_through(self):
        c = _make()
        target = WindowTarget(window_id="w1", name="Win", trigger=GlobalTrigger.NOT_CHOSEN)
        c.fg.set(target)
        assert c.lc.current_app() == target


# ── on_tile_activated ───────────────────────────────────────────────────────

class TestOnTileActivated:
    def test_window_target_restores(self):
        c = _make()
        target = WindowTarget(window_id="w1", name="Win", trigger=GlobalTrigger.NOT_CHOSEN)
        c.lc.on_tile_activated(target)
        # restore path: foreground set, window activated, handler popped
        assert c.fg.current == target
        c.wm.activate_window.assert_called_once_with("w1")
        c.gamepad.pop_handler.assert_called_once_with(c.pad)
        assert c.view.withdrawn == 1  # non-fullscreen → truly hidden
        c.dh.arm.assert_not_called()

    def test_running_app_restores_not_launches(self):
        c = _make()
        c.am.is_running.return_value = True
        c.lc.on_tile_activated(AppTarget(index=0, app_id="app0", name="App"))
        c.am.launch.assert_not_called()
        assert (c.view.hidden, c.view.withdrawn) == (1, 0)

    def test_steam_game_restores_via_window_when_forwarder_exited(self):
        # The `steam steam://...` forwarder has exited (AppManager: not running),
        # but the game window is still up — choosing the tile must restore the
        # game, not relaunch it.
        c = _make(apps=[_steam_game_app()])
        c.am.is_running.return_value = False
        c.wm.cached_windows.return_value = [
            Window(id="g1", title="Witcher 3", pid=200, resource_class="steam_app_292030",
                   fullscreen=True),
        ]
        c.lc.on_tile_activated(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        c.am.launch.assert_not_called()
        c.wm.activate_window.assert_called_once_with("g1")
        assert c.view.hidden == 1  # fullscreen → cede (stay on TOP)

    def test_windowed_steam_client_switches_to_big_picture(self):
        c = _make(apps=[_app(command="steam", id="steam")])
        c.am.is_running.return_value = True
        c.wm.cached_windows.return_value = [
            Window(id="s1", title="Steam", pid=300, resource_class="steam"),
        ]
        c.lc.on_tile_activated(AppTarget(index=0, app_id="steam", name="Steam"))
        c.am.hand_over.assert_called_once_with("steam", (), {})
        c.am.launch.assert_not_called()
        c.gamepad.pop_handler.assert_called_once_with(c.pad)

    def test_steam_client_in_the_tray_switches_to_big_picture(self):
        c = _make(apps=[_app(command="steam", id="steam")])
        c.am.is_running.return_value = True
        c.wm.cached_windows.return_value = []
        c.lc.on_tile_activated(AppTarget(index=0, app_id="steam", name="Steam"))
        c.am.hand_over.assert_called_once_with("steam", (), {})

    def test_steam_client_that_is_not_running_is_launched(self):
        c = _make(apps=[_app(command="steam", id="steam")])
        c.am.is_running.return_value = False
        c.wm.cached_windows.return_value = []
        c.lc.on_tile_activated(AppTarget(index=0, app_id="steam", name="Steam"))
        c.am.hand_over.assert_not_called()
        c.am.launch.assert_called_once()

    def test_steam_client_already_in_big_picture_is_only_restored(self):
        c = _make(apps=[_app(command="steam", id="steam")])
        c.am.is_running.return_value = True
        c.wm.cached_windows.return_value = [
            Window(id="bp", title="Steam Big Picture Mode", pid=300,
                   resource_class="steam", fullscreen=True),
        ]
        c.lc.on_tile_activated(AppTarget(index=0, app_id="steam", name="Steam"))
        c.am.hand_over.assert_not_called()
        assert c.view.hidden == 1

    def test_windowed_steam_does_not_divert_a_game_tile(self):
        c = _make(apps=[_steam_game_app()])
        c.am.is_running.return_value = False
        c.wm.cached_windows.return_value = [
            Window(id="s1", title="Steam", pid=300, resource_class="steam"),
        ]
        c.lc.on_tile_activated(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        c.am.hand_over.assert_not_called()

    def test_idle_app_launches_and_arms_hide(self):
        c = _make(apps=[_app(trigger=Trigger.HOME_HOLD)])
        c.am.is_running.return_value = False
        c.am.launch.return_value = True
        c.lc.on_tile_activated(AppTarget(index=0, app_id="app0", name="App"))
        app = c.apps[0]
        c.am.launch.assert_called_once_with(app.id, app.command, app.args, app.env)
        c.gamepad.set_app_btn_mode_trigger.assert_called_with(Trigger.HOME_HOLD)
        c.gamepad.pop_handler.assert_called_once_with(c.pad)
        c.dh.arm.assert_called_once_with(app)
        c.ds.arm.assert_called_once_with(app)
        c.tilebar.set_static_starting.assert_called_once_with(0)

    def test_launch_env_contributed_by_the_context(self):
        c = _make(launch_env=lambda app: {"MANGOHUD": "1"})
        c.am.is_running.return_value = False
        c.am.launch.return_value = True
        c.lc.on_tile_activated(AppTarget(index=0, app_id="app0", name="App"))
        app = c.apps[0]
        c.am.launch.assert_called_once_with(
            app.id, app.command, app.args, {"MANGOHUD": "1"}
        )

    def test_app_env_wins_over_the_context(self):
        apps = [App(name="App", command="prog", id="app0", env={"MANGOHUD": "0"})]
        c = _make(apps=apps, launch_env=lambda app: {"MANGOHUD": "1", "EXTRA": "x"})
        c.am.is_running.return_value = False
        c.am.launch.return_value = True
        c.lc.on_tile_activated(AppTarget(index=0, app_id="app0", name="App"))
        app = c.apps[0]
        c.am.launch.assert_called_once_with(
            app.id, app.command, app.args, {"MANGOHUD": "0", "EXTRA": "x"}
        )

    def test_failed_launch_does_not_arm_hide(self):
        c = _make()
        c.am.is_running.return_value = False
        c.am.launch.return_value = False
        c.lc.on_tile_activated(AppTarget(index=0, app_id="app0", name="App"))
        c.dh.arm.assert_not_called()
        c.ds.arm.assert_not_called()
        c.tilebar.set_static_starting.assert_not_called()

    def test_refused_launch_gives_the_desktop_back(self):
        c = _make()
        c.am.is_running.return_value = False
        c.am.launch.return_value = False
        c.lc.on_tile_activated(AppTarget(index=0, app_id="app0", name="App"))
        assert c.fg.is_idle()
        c.gamepad.push_handler.assert_called_with(c.pad)

    def test_steam_game_whose_tile_started_the_client_is_handed_to_it(self):
        c = _make(apps=[_steam_game_app()])
        c.am.is_running.return_value = True
        c.lc.on_tile_activated(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        app = c.apps[0]
        c.am.launch.assert_not_called()
        c.am.hand_over.assert_called_once_with(app.command, app.args, app.env)
        c.dh.arm.assert_called_once_with(app)
        c.ds.arm.assert_called_once_with(app)
        assert (_FORWARDER_CEDE_GRACE_MS, ANY) in c.scheduler.calls

    def test_steam_game_without_the_client_under_its_tile_is_launched(self):
        c = _make(apps=[_steam_game_app()])
        c.am.is_running.return_value = False
        c.am.launch.return_value = True
        c.lc.on_tile_activated(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        c.am.launch.assert_called_once()
        c.am.hand_over.assert_not_called()

    def test_closing_app_activation_is_ignored(self):
        """Activating an app tile mid-shutdown is a no-op (the relocated guard)."""
        c = _make()
        c.tilebar.is_closing.return_value = True
        c.lc.on_tile_activated(AppTarget(index=0, app_id="app0", name="App"))
        assert c.fg.is_idle()              # foreground untouched
        c.am.launch.assert_not_called()
        c.am.is_running.assert_not_called()
        assert c.view.hidden == 0


# ── dispatch_tile_action (tile Popover) ──────────────────────────────────────

class TestDispatchTileAction:
    def test_launch_activates_target(self):
        from domain.menu.entry import LAUNCH
        from domain.menu.item import MenuItem
        c = _make()
        c.am.is_running.return_value = False
        c.am.launch.return_value = True
        target = AppTarget(index=0, app_id="app0", name="App")
        c.lc.dispatch_tile_action(MenuItem("Launch", LAUNCH, target=target))
        c.am.launch.assert_called_once()
        assert c.fg.current == target

    def test_restore_activates_target(self):
        from domain.menu.entry import RESTORE
        from domain.menu.item import MenuItem
        c = _make()
        c.am.is_running.return_value = True
        target = AppTarget(index=0, app_id="app0", name="App")
        c.lc.dispatch_tile_action(MenuItem("Restore", RESTORE, target=target))
        assert (c.view.hidden, c.view.withdrawn) == (1, 0)

    def test_close_requests_close(self):
        from domain.menu.entry import CLOSE
        from domain.menu.item import MenuItem
        c = _make()
        target = AppTarget(index=0, app_id="app0", name="App")
        c.lc.dispatch_tile_action(MenuItem("Close", CLOSE, target=target))
        assert c.view.confirm is not None  # request_close_app opened a confirm


# ── restore_app ─────────────────────────────────────────────────────────────

class TestRestoreApp:
    def test_app_target_uses_app_trigger_and_arranges(self):
        c = _make(apps=[_app(trigger=Trigger.HOME_HOLD)])
        c.am.running_pid.return_value = 4321
        c.lc.restore_app(AppTarget(index=0, app_id="app0", name="App"))
        c.gamepad.set_app_btn_mode_trigger.assert_called_once_with(Trigger.HOME_HOLD)
        c.wm.activate_windows_for_pids.assert_called_once_with({4321})
        c.gamepad.pop_handler.assert_called_once_with(c.pad)
        assert (c.view.hidden, c.view.withdrawn) == (1, 0)

    def test_window_target_uses_own_trigger(self):
        c = _make()
        target = WindowTarget(window_id="w9", name="Win", trigger=Trigger.HOME_HOLD)
        c.lc.restore_app(target)
        c.gamepad.set_app_btn_mode_trigger.assert_called_once_with(Trigger.HOME_HOLD)
        c.wm.activate_window.assert_called_once_with("w9")
        assert c.view.withdrawn == 1  # non-fullscreen → truly hidden

    def test_steam_game_raised_by_window_identity_not_process(self):
        # The shared Steam process must not be activated — its steam_app_<id>
        # window is brought to the front instead, so we land on the game.
        c = _make(apps=[_steam_game_app()])
        c.am.running_pid.return_value = None      # forwarder already exited
        c.am.all_running_pids.return_value = []
        c.wm.cached_windows.return_value = [
            Window(id="g1", title="Witcher 3", pid=200, resource_class="steam_app_292030",
                   fullscreen=True),
            Window(id="s1", title="Steam",     pid=100, resource_class="steam"),
        ]
        c.lc.restore_app(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        c.wm.activate_window.assert_called_once_with("g1")
        c.wm.activate_windows_for_pids.assert_not_called()
        assert c.view.hidden == 1  # fullscreen → cede (stay on TOP)

    def test_steam_game_minimizes_others_but_spares_the_steam_tree(self):
        # The game is a descendant of the Steam process tree, so the tracked
        # Steam pid is left out of the minimize set (pid-subtree expansion would
        # otherwise sweep the game window down too).
        c = _make(apps=[_steam_game_app()])
        c.am.running_pid.return_value = 100       # the shared Steam client pid
        c.am.all_running_pids.return_value = [100, 555]
        c.wm.cached_windows.return_value = [
            Window(id="g1", title="Witcher 3", pid=200, resource_class="steam_app_292030",
                   fullscreen=True),
        ]
        c.lc.restore_app(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        c.wm.activate_window.assert_called_once_with("g1")
        c.wm.minimize_windows_for_pids.assert_called_once_with({555})

    def test_steam_game_falls_back_to_process_when_window_not_mapped(self):
        # Game still loading (no steam_app_<id> window yet) — surface the Steam
        # client rather than nothing.
        c = _make(apps=[_steam_game_app()])
        c.am.running_pid.return_value = 100
        c.am.all_running_pids.return_value = [100]
        c.wm.cached_windows.return_value = []
        c.lc.restore_app(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        c.wm.activate_windows_for_pids.assert_called_once_with({100})

    def test_pinned_external_app_raised_by_window_identity(self):
        # A pinned app that is running but was not launched by us has no tracked
        # pid; it is raised by its window (matched via the carried StartupWMClass)
        # instead of the no-op activate-by-pid path.
        c = _make(apps=[App(name="Konsole", command="konsole", id="konsole",
                             wm_class="org.kde.konsole")])
        c.am.running_pid.return_value = None         # not tracked — started externally
        c.am.all_running_pids.return_value = []
        c.wm.cached_windows.return_value = [
            Window(id="k1", title="Konsole", pid=200, resource_class="org.kde.konsole"),
        ]
        c.lc.restore_app(AppTarget(index=0, app_id="konsole", name="Konsole"))
        c.wm.activate_window.assert_called_once_with("k1")
        c.wm.activate_windows_for_pids.assert_not_called()
        assert (c.view.hidden, c.view.withdrawn) == (1, 0)


# ── arrange_windows ─────────────────────────────────────────────────────────

class TestArrangeWindows:
    def test_activates_target_and_minimizes_others(self):
        c = _make()
        c.am.all_running_pids.return_value = [100, 200, 300]
        c.lc.arrange_windows(activate_pid=200)
        c.wm.activate_windows_for_pids.assert_called_once_with({200})
        c.wm.minimize_windows_for_pids.assert_called_once_with({100, 300})

    def test_no_target_minimizes_all_running(self):
        c = _make()
        c.am.all_running_pids.return_value = [100, 200]
        c.lc.arrange_windows()
        c.wm.activate_windows_for_pids.assert_not_called()
        c.wm.minimize_windows_for_pids.assert_called_once_with({100, 200})

    def test_nothing_running_is_noop(self):
        c = _make()
        c.am.all_running_pids.return_value = []
        c.lc.arrange_windows(activate_pid=7)
        c.wm.minimize_windows_for_pids.assert_not_called()


# ── on_app_finished ─────────────────────────────────────────────────────────

class TestOnAppFinished:
    def test_reactivates_when_hidden(self):
        c = _make(visible=False)
        c.fg.set(AppTarget(index=0, app_id="app0", name="App"))
        c.lc.on_app_finished("app0")
        c.dh.cancel.assert_called_once()
        assert c.view.dialog_closed == 1
        assert c.view.shown == 1          # desktop brought back
        assert c.fg.is_idle()             # foreground cleared (was app0)
        c.gamepad.push_handler.assert_called_with(c.pad)

    def test_does_not_reshow_when_visible(self):
        c = _make(visible=True)
        c.gamepad.top_handler.return_value = c.pad
        c.fg.set(AppTarget(index=0, app_id="app0", name="App"))
        c.lc.on_app_finished("app0")
        assert c.view.shown == 0          # already visible — no re-show
        c.gamepad.push_handler.assert_not_called()

    def test_app_dying_before_its_window_gives_the_pad_back(self):
        c = _make(visible=True)
        c.fg.set(AppTarget(index=0, app_id="app0", name="App"))
        c.lc.on_app_finished("app0")
        assert c.view.shown == 0
        c.gamepad.push_handler.assert_called_with(c.pad)

    def test_keeps_foreground_for_other_app(self):
        c = _make(visible=True)
        c.fg.set(AppTarget(index=2, app_id="other", name="Other"))
        c.lc.on_app_finished("app0")      # a different app exited
        assert c.fg.current == AppTarget(index=2, app_id="other", name="Other")

    def test_defers_when_forwarder_exits_but_window_lives(self):
        """A flatpak/single-instance launcher exits while the app's window stays
        up: don't bounce the Desktop back — leave the return to deferred_show."""
        c = _make(visible=False)
        c.fg.set(AppTarget(index=0, app_id="app0", name="App"))
        c.wm.cached_windows.return_value = [
            Window(id="w1", title="App", pid=999, resource_class="prog"),
        ]
        c.lc.on_app_finished("app0")
        assert c.view.shown == 0           # KD not bounced over the app
        c.ds.cancel.assert_not_called()    # window-gone watcher stays armed
        assert c.fg.current == AppTarget(index=0, app_id="app0", name="App")

    def test_steam_forwarder_awaits_window_when_it_exits_before_the_game(self):
        """Steam already running: the forwarder hands off and exits before the game
        draws a window. KD must not bounce back to the Home view — the game maps a
        moment later, and the armed window machinery cedes for it."""
        c = _make(apps=[_steam_game_app(appid="292030", id="witcher3")], visible=False)
        c.fg.set(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        c.wm.cached_windows.return_value = []       # the game's window is not up yet
        c.lc.on_app_finished("witcher3")
        c.dh.cancel.assert_not_called()             # launch machinery left armed
        c.ds.cancel.assert_not_called()
        c.cd.cancel.assert_not_called()
        assert c.view.shown == 0                    # not bounced to the Home view
        assert c.fg.current == AppTarget(index=0, app_id="witcher3", name="Witcher 3")
        assert c.scheduler.calls[-1][0] == _FORWARDER_CEDE_GRACE_MS

    def test_heroic_game_awaited_when_heroic_was_already_open(self):
        c = _make(apps=[_heroic_game_app()], visible=False,
                  processes=ProcessTree(runs=lambda name: name == "heroic"))
        c.fg.set(AppTarget(index=0, app_id="styx", name="Styx"))
        c.lc.on_app_finished("styx")
        assert c.view.shown == 0
        assert c.fg.current == AppTarget(index=0, app_id="styx", name="Styx")
        assert c.scheduler.calls[-1][0] == _FORWARDER_CEDE_GRACE_MS

    def test_heroic_that_quit_with_its_game_returns_to_the_desktop(self):
        c = _make(apps=[_heroic_game_app()], visible=False)
        c.fg.set(AppTarget(index=0, app_id="styx", name="Styx"))
        c.lc.on_app_finished("styx")
        assert c.fg.is_idle()

    def test_big_picture_awaited_when_steam_already_runs(self):
        """The Steam tile over a Steam sitting in the tray: `steam steam://open/bigpicture`
        hands the URL over and exits before Big Picture maps, which must not bring the
        Home view back over it."""
        c = _make(apps=[_app(command="steam", id="steam")], visible=False)
        c.fg.set(AppTarget(index=0, app_id="steam", name="Steam"))
        c.wm.cached_windows.return_value = []
        c.lc.on_app_finished("steam")
        c.ds.cancel.assert_not_called()
        c.cd.cancel.assert_not_called()
        assert c.view.shown == 0
        assert c.fg.current == AppTarget(index=0, app_id="steam", name="Steam")
        assert c.scheduler.calls[-1][0] == _FORWARDER_CEDE_GRACE_MS

    def test_steam_client_quitting_after_big_picture_returns_to_the_desktop(self):
        c = _make(apps=[_app(command="steam", id="steam")], visible=False)
        c.ds.has_seen_window = True
        c.fg.set(AppTarget(index=0, app_id="steam", name="Steam"))
        c.wm.cached_windows.return_value = []
        c.lc.on_app_finished("steam")
        assert c.fg.is_idle()
        assert c.view.shown == 1

    def test_steam_forwarder_awaited_after_the_deferred_hide_disarmed(self):
        """DeferredHide gives up on a window that never came within its own few
        seconds; a forwarder outliving that must still not read as the game ending."""
        c = _make(apps=[_steam_game_app(appid="292030", id="witcher3")], visible=False)
        c.dh.is_armed = False
        c.fg.set(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        c.wm.cached_windows.return_value = []
        c.lc.on_app_finished("witcher3")
        assert c.view.shown == 0
        assert c.scheduler.calls[-1][0] == _FORWARDER_CEDE_GRACE_MS

    def test_steam_client_quitting_after_the_game_is_not_a_handoff_watcher_armed(self):
        """The same exit with the watcher still armed — it can miss its shot, and the
        game having been up is what says the launch is over."""
        c = _make(apps=[_steam_game_app(appid="292030", id="witcher3")], visible=False)
        c.ds.has_seen_window = True                 # the game was on the screen
        c.fg.set(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        c.wm.cached_windows.return_value = []       # and is gone now
        c.lc.on_app_finished("witcher3")
        assert c.fg.is_idle()
        assert c.view.shown == 1

    def test_steam_client_quitting_after_the_game_is_not_a_handoff(self):
        """A cold-started game tile *is* the Steam client, so its process outlives the
        game and ends when Steam quits. The window watcher has long since returned the
        Desktop by then — that exit ends the app, and must not read as a launch."""
        c = _make(apps=[_steam_game_app(appid="292030", id="witcher3")], visible=False)
        c.ds.is_armed = False                       # the game's window came and went
        c.fg.set(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        c.wm.cached_windows.return_value = []
        c.lc.on_app_finished("witcher3")
        assert c.fg.is_idle()
        assert c.view.shown == 1

    def test_game_that_showed_a_window_arms_no_forwarder_grace_on_exit(self):
        """A game whose window mapped and then closed has finished, so its exit must
        not schedule the grace that waits for a window still to come."""
        c = _make(apps=[_steam_game_app(appid="292030", id="witcher3")], visible=False)
        c.ds.has_seen_window = True
        c.fg.set(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        c.wm.cached_windows.return_value = []
        c.lc.on_app_finished("witcher3")
        assert c.fg.is_idle()
        assert c.view.shown == 1
        assert all(delay != _FORWARDER_CEDE_GRACE_MS for delay, _ in c.scheduler.calls)

    def _steam_launch_with_the_bare_desktop_in_front(self, *, game_was_up=False, app=None):
        c = _make(apps=[app or _steam_game_app(appid="292030", id="witcher3")], visible=False)
        c.lc.on_tile_activated(AppTarget(index=0, app_id=c.apps[0].id, name="Witcher 3"))
        c.ds.has_seen_window = game_was_up
        return c, c.lc.return_unless_a_launch_is_due()

    def test_the_desktop_waits_while_steam_still_owes_a_window(self):
        c, returned = self._steam_launch_with_the_bare_desktop_in_front()
        assert returned is False
        assert c.view.shown == 0

    def test_the_desktop_returns_once_the_steam_game_has_been_up(self):
        c, returned = self._steam_launch_with_the_bare_desktop_in_front(game_was_up=True)
        assert returned is True
        assert c.view.shown == 1

    def test_a_game_that_is_gone_does_not_stay_in_front_of_the_returned_desktop(self):
        c, _ = self._steam_launch_with_the_bare_desktop_in_front(game_was_up=True)
        assert c.fg.is_idle()

    def test_a_game_still_closing_when_the_desktop_returns_leaves_the_front_once_gone(self):
        c = _make(apps=[_steam_game_app(appid="292030", id="witcher3")], visible=False)
        c.fg.set(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        c.wm.cached_windows.return_value = [
            Window(id="1", title="Witcher 3", pid=7, resource_class="steam_app_292030")]
        c.lc.return_unless_a_launch_is_due()
        c.lc.check_pending_return()
        assert not c.fg.is_idle()
        c.wm.cached_windows.return_value = []
        c.lc.check_pending_return()
        assert c.fg.is_idle()

    def test_a_game_closing_behind_an_app_picked_since_does_not_bring_the_desktop_back(self):
        c = _make(apps=[_steam_game_app(appid="292030", id="witcher3"), _app()], visible=False)
        c.fg.set(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        c.wm.cached_windows.return_value = [
            Window(id="1", title="Witcher 3", pid=7, resource_class="steam_app_292030")]
        c.lc.return_unless_a_launch_is_due()
        c.lc.on_tile_activated(AppTarget(index=1, app_id=c.apps[1].id, name=c.apps[1].name))
        c.wm.cached_windows.return_value = []
        c.lc.check_pending_return()
        assert c.fg.current.app_id == c.apps[1].id

    @pytest.mark.parametrize("still_running", [True, False])
    def test_a_gap_between_two_windows_of_a_running_app_brings_no_desktop_back(self, still_running):
        c = _make(visible=False)
        c.fg.set(AppTarget(index=0, app_id=c.apps[0].id, name=c.apps[0].name))
        c.am.is_running.return_value = still_running
        c.ds.has_seen_window = True
        assert c.lc.return_unless_a_launch_is_due() is not still_running
        assert c.view.shown == (0 if still_running else 1)

    def test_the_desktop_returns_from_an_app_that_never_shows_a_window_of_its_own(self):
        c, returned = self._steam_launch_with_the_bare_desktop_in_front(app=_app())
        assert returned is True
        assert c.view.shown == 1

    def test_steam_forwarder_returns_when_its_window_is_late(self):
        """The grace elapses with no game window, so take the screen back rather than
        sit ceded behind nothing."""
        c = _make(apps=[_steam_game_app(appid="292030", id="witcher3")], visible=False)
        c.fg.set(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        c.wm.cached_windows.return_value = []
        c.lc.on_app_finished("witcher3")
        c.scheduler.calls[-1][1]()                  # the grace elapses, still no window
        c.dh.cancel.assert_called_once()
        assert c.view.shown == 1
        assert c.fg.is_idle()

    def test_steam_forwarder_grace_is_noop_once_the_game_is_up(self):
        """If the game did map within the grace, it must not yank the screen out from
        under a running game."""
        c = _make(apps=[_steam_game_app(appid="292030", id="witcher3")], visible=False)
        c.fg.set(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        c.wm.cached_windows.return_value = []
        c.lc.on_app_finished("witcher3")
        c.wm.cached_windows.return_value = [
            Window(id="w1", title="Witcher 3", pid=999, resource_class="steam_app_292030"),
        ]
        c.scheduler.calls[-1][1]()                  # grace fires, but the game is up
        c.dh.cancel.assert_not_called()
        assert c.view.shown == 0
        assert c.fg.current == AppTarget(index=0, app_id="witcher3", name="Witcher 3")

    def test_steam_forwarder_grace_spares_whatever_took_over(self):
        """The grace outlives the launch it was armed for. Firing on a launch that has
        since ended would take the screen from the app running by then — and leave that
        app in the foreground while the Home view sat over it."""
        c = _make(apps=[_steam_game_app(appid="292030", id="witcher3"), _app(id="steam")],
                  visible=False)
        c.fg.set(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        c.wm.cached_windows.return_value = []
        c.lc.on_app_finished("witcher3")
        c.lc.on_tile_activated(AppTarget(index=1, app_id="steam", name="Steam"))
        c.view.hide_view()                          # ceded to Steam

        c.scheduler.calls[-1][1]()                  # the stale grace fires
        assert c.view.is_visible() is False
        assert c.fg.current == AppTarget(index=1, app_id="steam", name="Steam")


# ── on_app_launch_failed ────────────────────────────────────────────────────

class TestOnAppLaunchFailed:
    def test_cancels_hide_clears_fg_and_shows_error(self):
        c = _make(visible=False)
        c.fg.set(AppTarget(index=0, app_id="app0", name="App"))
        c.lc.on_app_launch_failed("app0", "command not found")
        c.dh.cancel.assert_called_once()
        assert c.fg.is_idle()
        assert c.view.shown == 1          # reactivated for the dialog
        assert len(c.view.errors) == 1
        assert "command not found" in c.view.errors[0]


# ── check_active_dyn_gone ───────────────────────────────────────────────────

class TestCheckActiveDynGone:
    def test_clears_and_reactivates_when_window_gone(self):
        c = _make(visible=True)
        c.tilebar.has_dynamic_window.return_value = False
        c.gamepad.top_handler.return_value = c.pad  # we own the stack
        c.fg.set(WindowTarget(window_id="w1", name="Win"))
        c.lc.check_active_dyn_gone()
        assert c.fg.is_idle()
        assert c.view.activated == 1

    def test_noop_when_window_still_present(self):
        c = _make(visible=True)
        c.tilebar.has_dynamic_window.return_value = True
        c.fg.set(WindowTarget(window_id="w1", name="Win"))
        c.lc.check_active_dyn_gone()
        assert c.fg.current == WindowTarget(window_id="w1", name="Win")
        assert c.view.activated == 0

    def test_noop_when_foreground_is_app(self):
        c = _make(visible=True)
        c.fg.set(AppTarget(index=0, app_id="app0", name="App"))
        c.lc.check_active_dyn_gone()
        c.tilebar.has_dynamic_window.assert_not_called()

    def test_does_not_steal_handler_owned_by_overlay(self):
        c = _make(visible=True)
        c.tilebar.has_dynamic_window.return_value = False
        c.gamepad.top_handler.return_value = object()  # someone else on top
        c.fg.set(WindowTarget(window_id="w1", name="Win"))
        c.lc.check_active_dyn_gone()
        assert c.fg.is_idle()             # still drops the dead window
        assert c.view.activated == 0      # but does not reactivate


# ── request_close_app ───────────────────────────────────────────────────────

class TestRequestCloseApp:
    def test_opens_confirm_dialog(self):
        c = _make()
        c.lc.request_close_app(AppTarget(index=0, app_id="app0", name="App"))
        assert c.view.confirm is not None

    def test_confirm_terminates_running_app(self):
        c = _make(visible=True)
        c.am.is_running.return_value = True
        c.lc.request_close_app(AppTarget(index=0, app_id="app0", name="App"))
        _, on_confirmed, _ = c.view.confirm
        on_confirmed()
        c.tilebar.set_static_closing.assert_called_once_with(0)
        c.am.terminate.assert_called_once_with("app0")

    def _close_where_termination_gives_no_warning(self, *windows):
        c = _make(apps=[_app(command="C:/launcher.exe")],
                  processes=ProcessTree(parent_of={300: 200, 200: 100}.get))
        c.am.terminates_without_warning = True
        c.am.is_running.return_value = True
        c.am.running_pid.return_value = 100
        c.wm.cached_windows.return_value = list(windows)
        c.lc.request_close_app(AppTarget(index=0, app_id="app0", name="App"))
        _, on_confirmed, _ = c.view.confirm
        on_confirmed()
        return c

    def test_an_app_that_would_get_no_warning_is_asked_through_its_windows(self):
        c = self._close_where_termination_gives_no_warning(
            Window(id="detached", title="", pid=900, resource_class="launcher.exe"),
            Window(id="descendant", title="", pid=300, resource_class="game"),
            Window(id="foreign", title="", pid=901, resource_class="other"),
            Window(id="unknown", title="", pid=0, resource_class="other"))
        assert [call.args[0] for call in c.wm.close_window.call_args_list] == [
            "detached", "descendant"]
        c.am.terminate.assert_not_called()
        c.am.terminate_if_it_stays.assert_called_once_with("app0")

    def test_an_app_with_no_window_to_ask_is_terminated_at_once(self):
        c = self._close_where_termination_gives_no_warning(
            Window(id="foreign", title="", pid=901, resource_class="other"))
        c.wm.close_window.assert_not_called()
        c.am.terminate.assert_called_once_with("app0")

    def test_confirm_closes_windows_when_no_live_process(self):
        c = _make(apps=[_app(command="/usr/bin/player")])
        c.am.is_running.return_value = False
        c.wm.cached_windows.return_value = [
            Window(id="win1", title="", resource_class="Player"),
            Window(id="win2", title="", resource_class="other"),
        ]
        c.lc.request_close_app(AppTarget(index=0, app_id="app0", name="Player"))
        _, on_confirmed, _ = c.view.confirm
        on_confirmed()
        c.am.terminate.assert_not_called()
        c.wm.close_window.assert_called_once_with("win1")

    def _close_steam_started_by_a_game_tile(self, *windows):
        c = _make(apps=[_app(command="steam", id="steam"), _steam_game_app()], visible=True)
        c.am.is_running.side_effect = lambda app_id: app_id == "witcher3"
        c.wm.cached_windows.return_value = list(windows)
        c.lc.request_close_app(AppTarget(index=0, app_id="steam", name="Steam"))
        _, on_confirmed, _ = c.view.confirm
        on_confirmed()
        return c

    def test_steam_started_by_a_game_tile_is_asked_to_exit(self):
        c = self._close_steam_started_by_a_game_tile(
            Window(id="s1", title="Steam", pid=100, resource_class="steam"))
        c.am.hand_over.assert_called_once_with("steam", ("-shutdown",))
        c.wm.close_window.assert_not_called()
        c.am.terminate.assert_not_called()

    def test_steam_gone_before_the_confirmation_is_not_started_by_its_exit_command(self):
        c = self._close_steam_started_by_a_game_tile()
        c.am.hand_over.assert_not_called()

    def test_steam_game_close_closes_window_and_spares_steam(self):
        # Even with the shared Steam client alive, closing a game must close the
        # game's own window — never terminate the Steam process.
        c = _make(apps=[_steam_game_app()], visible=True)
        c.am.is_running.return_value = True
        c.wm.cached_windows.return_value = [
            Window(id="g1", title="Witcher 3", pid=200, resource_class="steam_app_292030"),
            Window(id="s1", title="Steam",     pid=100, resource_class="steam"),
        ]
        c.lc.request_close_app(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        _, on_confirmed, _ = c.view.confirm
        on_confirmed()
        c.am.terminate.assert_not_called()
        c.wm.close_window.assert_called_once_with("g1")
        c.tilebar.set_static_closing.assert_called_once_with(0)

    def _close_gothic(self, game_parent):
        c = _make(apps=[_lutris_game_app()],
                  processes=ProcessTree(parent_of={300: game_parent}.get))
        c.am.is_running.return_value = True
        c.am.running_pid.return_value = 100
        c.wm.cached_windows.return_value = [
            Window(id="g1", title="Gothic", pid=300, game_identity=LUTRIS.game_identity("Gothic")),
            Window(id="l1", title="Lutris", pid=200, resource_class="net.lutris.lutris"),
        ]
        c.lc.request_close_app(AppTarget(index=0, app_id="gothic", name="Gothic"))
        _, on_confirmed, _ = c.view.confirm
        on_confirmed()
        return c

    def test_a_game_run_by_an_already_open_lutris_closes_by_its_window(self):
        c = self._close_gothic(game_parent=200)
        c.am.terminate.assert_not_called()
        c.wm.close_window.assert_called_once_with("g1")

    def test_a_game_run_by_our_own_lutris_closes_with_it(self):
        c = self._close_gothic(game_parent=100)
        c.am.terminate.assert_called_once_with("gothic")
        c.wm.close_window.assert_not_called()

    def test_confirm_closes_window_target(self):
        c = _make()
        target = WindowTarget(window_id="w5", name="Win")
        c.fg.set(target)
        c.lc.request_close_app(target)
        _, on_confirmed, _ = c.view.confirm
        on_confirmed()
        c.wm.close_window.assert_called_once_with("w5")
        assert c.fg.is_idle()

    def test_cancel_from_desktop_restores_view(self):
        c = _make(visible=True)            # opened from the tile menu
        c.lc.request_close_app(AppTarget(index=0, app_id="app0", name="App"))
        _, _, on_cancelled = c.view.confirm
        on_cancelled()
        # restore_desktop_view path raises the desktop via KWin
        c.wm.raise_self.assert_called_once()
        assert c.view.hidden == 0

    def test_cancel_over_app_restores_app(self):
        c = _make(visible=False)           # overlay opened over the running app
        c.am.is_running.return_value = True
        c.lc.request_close_app(AppTarget(index=0, app_id="app0", name="App"))
        _, _, on_cancelled = c.view.confirm
        on_cancelled()
        assert (c.view.hidden, c.view.withdrawn) == (1, 0)


# ── foreground_is_game (gates the in-game HUD toggle) ────────────────────────

def _game_app():
    return App(name="Game", command="game", id="game0", categories=("Game",))


class TestForegroundIsGame:
    def test_idle_is_not_a_game(self):
        assert _make().lc.foreground_is_game() is False

    def test_category_game_tile_qualifies(self):
        # No spawned window → falls back to the tile's Categories=Game (signal C).
        c = _make(apps=[_game_app()])
        c.fg.set(AppTarget(index=0, app_id="game0", name="Game", is_game=True))
        c.wm.cached_windows.return_value = []
        assert c.lc.foreground_is_game() is True

    def test_plain_app_tile_does_not_qualify(self):
        c = _make(apps=[_app()])
        c.fg.set(AppTarget(index=0, app_id="app0", name="App"))
        c.wm.cached_windows.return_value = []
        assert c.lc.foreground_is_game() is False

    def test_steam_spawned_game_window_qualifies(self):
        c = _make(
            apps=[_app(command="steam")],
            is_game_pid={500: True}.get,
        )
        c.fg.set(AppTarget(index=0, app_id="app0", name="Steam"))
        c.wm.cached_windows.return_value = [
            Window(id="g1", title="KCD", pid=500, active=True, fullscreen=True,
                   resource_class="kcd"),
        ]
        assert c.lc.foreground_is_game() is True

    def test_steam_ui_without_game_does_not_qualify(self):
        # Steam's own window active (no spawned game) → launcher UI, not a game.
        c = _make(apps=[_app(command="steam")])
        c.fg.set(AppTarget(index=0, app_id="app0", name="Steam"))
        c.wm.cached_windows.return_value = [
            Window(id="s1", title="Steam", pid=100, active=True, resource_class="steam"),
        ]
        assert c.lc.foreground_is_game() is False

    def test_external_window_target_under_launcher_qualifies(self):
        # A directly-activated external game-window tile, classified by its pid.
        c = _make(is_game_pid={500: True}.get)
        c.fg.set(WindowTarget(window_id="g1", name="KCD", pid=500))
        assert c.lc.foreground_is_game() is True

    def test_external_window_target_not_a_game(self):
        c = _make(is_game_pid=lambda _: False)
        c.fg.set(WindowTarget(window_id="w1", name="Firefox", pid=500))
        assert c.lc.foreground_is_game() is False

    def test_is_game_pid_used_for_spawned_window(self):
        c = _make(
            apps=[_app(command="steam")],
            is_game_pid={777: True}.get,
        )
        c.fg.set(AppTarget(index=0, app_id="app0", name="Steam"))
        c.wm.cached_windows.return_value = [
            Window(id="g1", title="Witcher 3", pid=777, active=True, fullscreen=True,
                   resource_class="witcher3"),
        ]
        assert c.lc.foreground_is_game() is True

    def test_is_game_pid_rejects_non_game_window(self):
        c = _make(
            apps=[_app(command="steam")],
            is_game_pid=lambda _pid: False,
        )
        c.fg.set(AppTarget(index=0, app_id="app0", name="Steam"))
        c.wm.cached_windows.return_value = [
            Window(id="w1", title="Notepad", pid=777, active=True, resource_class="notepad"),
        ]
        assert c.lc.foreground_is_game() is False

    def test_is_game_pid_used_for_window_target(self):
        c = _make(is_game_pid={500: True}.get)
        c.fg.set(WindowTarget(window_id="g1", name="Witcher 3", pid=500))
        assert c.lc.foreground_is_game() is True

    def test_bundled_app_playing_video_is_not_a_game(self):
        # The bundled File Browser / YouTube run as `python3`, so their window is
        # not attributed to the tile — but accelerated playback must not make the
        # HUD toggle appear.
        c = _make(
            apps=[_app(command="file_browser.sh")],
            is_game_pid=lambda _pid: False,
        )
        c.fg.set(AppTarget(index=0, app_id="app0", name="File Browser"))
        c.wm.cached_windows.return_value = [
            Window(id="fb1", title="File Browser", pid=321, active=True,
                   resource_class="python3"),
        ]
        assert c.lc.foreground_is_game() is False

    def test_game_tile_qualifies_despite_unmatched_window(self):
        # A native game whose window class does not match its tile: the tile's
        # Categories=Game settles it, without asking the process.
        c = _make(apps=[_game_app()], is_game_pid=lambda _pid: False)
        c.fg.set(AppTarget(index=0, app_id="game0", name="Game"))
        c.wm.cached_windows.return_value = [
            Window(id="g1", title="Game", pid=555, active=True, resource_class="game_x"),
        ]
        assert c.lc.foreground_is_game() is True


class TestForegroundGamePid:
    """The process the HUD has to be loaded into to reach the screen."""

    def test_idle_has_no_pid(self):
        assert _make().lc.foreground_game_pid() is None

    def test_window_target_answers_with_its_own_pid(self):
        c = _make()
        c.fg.set(WindowTarget(window_id="g1", name="KCD", pid=500))
        assert c.lc.foreground_game_pid() == 500

    def test_spawned_game_window_wins_over_the_launcher_tile(self):
        """The tile is the launcher and its process is the launcher's; the game
        draws from its own, in a window that matches no tile."""
        c = _make(apps=[_app(command="steam")])
        c.am.running_pid.return_value = 100
        c.fg.set(AppTarget(index=0, app_id="app0", name="Steam"))
        c.wm.cached_windows.return_value = [
            Window(id="g1", title="KCD", pid=500, active=True, fullscreen=True,
                   resource_class="kcd"),
        ]
        assert c.lc.foreground_game_pid() == 500

    def test_a_steam_game_tile_answers_with_its_own_window(self):
        """The tile's own process is the `steam://` forwarder, which handed the
        request to the running client and exited — and the window is the tile's own,
        so the launcher-spawned rule does not find it either."""
        c = _make(apps=[_steam_game_app(appid="379430", id="kcd")])
        c.am.running_pid.return_value = 100
        c.fg.set(AppTarget(index=0, app_id="kcd", name="KCD", is_game=True))
        c.wm.cached_windows.return_value = [
            Window(id="g1", title="KCD", pid=500, active=True, fullscreen=True,
                   resource_class="steam_app_379430"),
        ]
        assert c.lc.foreground_game_pid() == 500

    def test_falls_back_to_the_tiles_process(self):
        """With no window mapped yet there is nothing to read a pid off, and the
        process Kasual Desktop started is the best it has."""
        c = _make(apps=[_game_app()])
        c.am.running_pid.return_value = 321
        c.fg.set(AppTarget(index=0, app_id="game0", name="Game"))
        c.wm.cached_windows.return_value = []
        assert c.lc.foreground_game_pid() == 321


class TestDeferredShow:
    def test_restore_arms_show_watcher(self):
        c = _make()
        c.lc.restore_app(AppTarget(index=0, app_id="app0", name="App"))
        c.ds.arm.assert_called_once_with(c.apps[0])

    def test_restoring_dynamic_window_does_not_arm(self):
        c = _make()
        c.lc.restore_app(WindowTarget(window_id="w1", name="Win", trigger=GlobalTrigger.NOT_CHOSEN))
        c.ds.arm.assert_not_called()

    def test_windows_gone_reactivates_desktop(self):
        c = _make(visible=False)
        c.lc.on_app_windows_gone()
        assert c.view.is_visible() is True

    def test_windows_gone_clears_stale_foreground(self):
        c = _make(visible=False)
        c.fg.set(AppTarget(index=0, app_id="app0", name="App"))
        c.lc.on_app_windows_gone()
        assert c.fg.is_idle()

    def test_windows_gone_while_paused_keeps_desktop_down(self):
        c = _make(visible=False, paused=True)
        c.lc.on_app_windows_gone()
        assert c.view.is_visible() is False

    def test_reactivate_cancels_show_watcher(self):
        c = _make()
        c.lc.reactivate_desktop()
        c.ds.cancel.assert_called_once()

    def test_app_finished_cancels_show_watcher(self):
        c = _make()
        c.lc.on_app_finished("app0")
        c.ds.cancel.assert_called()

    def test_a_deferred_return_finishes_when_the_window_goes(self):
        """The window list is refreshed asynchronously, so an app that has just been
        killed still has a window when it is asked about — and the return waits. Nothing
        else would ever finish it: the foreground would stay on the dead app, and the
        Home menu would go on offering to close it."""
        c = _make(apps=[_app(command="files")])
        c.fg.set(AppTarget(index=0, app_id="app0", name="File Browser"))
        c.wm.cached_windows.return_value = [
            Window(id="w1", title="File Browser", pid=200, resource_class="files"),
        ]
        c.lc.on_app_finished("app0")
        assert not c.fg.is_idle()   # deferred: its window is (still) listed

        c.wm.cached_windows.return_value = []
        c.lc.check_pending_return()
        assert c.fg.is_idle()

    def test_a_pending_return_waits_for_the_window(self):
        c = _make(apps=[_app(command="files")])
        c.fg.set(AppTarget(index=0, app_id="app0", name="File Browser"))
        c.wm.cached_windows.return_value = [
            Window(id="w1", title="File Browser", pid=200, resource_class="files"),
        ]
        c.lc.on_app_finished("app0")
        c.lc.check_pending_return()
        assert not c.fg.is_idle()


# ── a launch that arrives after its grace ───────────────────────────────────

class TestAwaitedLaunch:
    """A Steam game can take minutes to draw: Steam is still starting, then the
    engine compiles shaders. The Desktop comes back rather than sit behind nothing,
    but the launch is still expected — otherwise the game maps over a KD that never
    ceded, with no foreground to name it and no HUD toggle on its menu.
    """

    def _awaiting(self):
        c = _make(apps=[_steam_game_app(appid="292030", id="witcher3")], visible=False)
        c.fg.set(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        c.wm.cached_windows.return_value = []
        c.lc.on_app_finished("witcher3")
        c.scheduler.calls[-1][1]()                  # the grace elapses, no window yet
        return c

    def _game_window(self):
        return Window(id="g1", title="Witcher 3", pid=999, fullscreen=True,
                      resource_class="steam_app_292030")

    def test_cedes_when_the_window_finally_maps(self):
        c = self._awaiting()
        c.wm.cached_windows.return_value = [self._game_window()]
        c.lc.check_awaited_launch()
        assert c.fg.current == AppTarget(index=0, app_id="witcher3", name="Witcher 3")
        assert c.view.hidden == 1                   # ceded under the fullscreen game
        c.ds.arm.assert_called_with(c.apps[0])
        c.cd.arm.assert_called_with(c.apps[0])

    def test_waits_while_no_window_is_there(self):
        c = self._awaiting()
        c.lc.check_awaited_launch()
        assert c.fg.is_idle()
        assert c.view.hidden == 0

    def test_leaves_alone_what_the_user_launched_meanwhile(self):
        c = self._awaiting()
        c.lc.on_tile_activated(AppTarget(index=0, app_id="other", name="Other"))
        c.wm.cached_windows.return_value = [self._game_window()]
        c.lc.check_awaited_launch()
        assert c.fg.current == AppTarget(index=0, app_id="other", name="Other")

    def test_cedes_only_once(self):
        c = self._awaiting()
        c.wm.cached_windows.return_value = [self._game_window()]
        c.lc.check_awaited_launch()
        c.lc.on_app_windows_gone()                  # the game is closed
        c.lc.check_awaited_launch()
        assert c.fg.is_idle()


class TestLaunchThroughABootstrap:
    def _launched_steam(self):
        c = _make(apps=[_app(command="steam", id="steam")], visible=True)
        c.am.is_running.return_value = False
        c.am.launch.return_value = True
        c.lc.on_tile_activated(AppTarget(index=0, app_id="steam", name="Steam"))
        c.am.is_running.return_value = True
        return c

    def _verifier(self):
        return Window(id="v1", title="Steam", pid=301, resource_class="steam")

    def _big_picture(self):
        return Window(id="bp", title="Steam Big Picture Mode", pid=303, active=True,
                      fullscreen=True, resource_class="steam")

    def _verifier_comes_and_goes(self, c):
        c.wm.cached_windows.return_value = [self._verifier()]
        c.lc.check_launch_landed()
        c.wm.cached_windows.return_value = []
        c.lc.check_launch_landed()
        c.lc.on_app_windows_gone()

    def test_the_desktop_returns_while_the_client_restarts(self):
        c = self._launched_steam()
        self._verifier_comes_and_goes(c)
        assert c.view.is_visible() is True
        assert c.fg.is_idle()

    def test_cedes_to_big_picture_after_the_restart(self):
        c = self._launched_steam()
        self._verifier_comes_and_goes(c)
        c.wm.cached_windows.return_value = [self._big_picture()]
        c.lc.check_launch_landed()
        c.lc.check_awaited_launch()
        assert c.fg.current.app_id == "steam"
        assert c.view.hidden == 1

    def test_keeps_waiting_through_a_second_verification(self):
        c = self._launched_steam()
        self._verifier_comes_and_goes(c)
        c.wm.cached_windows.return_value = [self._verifier()]
        c.lc.check_awaited_launch()
        self._verifier_comes_and_goes(c)
        c.wm.cached_windows.return_value = [self._big_picture()]
        c.lc.check_awaited_launch()
        assert c.fg.current.app_id == "steam"

    def test_closing_big_picture_is_not_a_restart(self):
        c = self._launched_steam()
        c.wm.cached_windows.return_value = [self._big_picture()]
        c.lc.check_launch_landed()
        c.wm.cached_windows.return_value = []
        c.lc.on_app_windows_gone()
        c.wm.cached_windows.return_value = [self._verifier()]
        c.lc.check_awaited_launch()
        assert c.fg.is_idle()

    def test_an_app_that_exits_with_its_window_is_not_awaited(self):
        c = self._launched_steam()
        c.am.is_running.return_value = False
        self._verifier_comes_and_goes(c)
        c.wm.cached_windows.return_value = [self._verifier()]
        c.lc.check_awaited_launch()
        assert c.fg.is_idle()

    def test_a_finished_client_is_no_longer_awaited(self):
        c = self._launched_steam()
        self._verifier_comes_and_goes(c)
        c.lc.on_app_finished("steam")
        c.wm.cached_windows.return_value = [self._verifier()]
        c.lc.check_awaited_launch()
        assert c.fg.is_idle()


class TestGameAfterItsLauncher:
    def _launched_game(self):
        c = _make(apps=[_steam_game_app(appid="292030", id="witcher3")], visible=True)
        c.am.is_running.return_value = False
        c.am.launch.return_value = True
        c.lc.on_tile_activated(AppTarget(index=0, app_id="witcher3", name="Witcher 3"))
        return c

    def _launcher(self):
        return Window(id="l1", title="REDlauncher", pid=500,
                      resource_class="steam_app_292030")

    def _game(self):
        return Window(id="g1", title="The Witcher 3", pid=600, active=True,
                      fullscreen=True, resource_class="steam_app_292030")

    def _launcher_comes_and_goes(self, c):
        c.wm.cached_windows.return_value = [self._launcher()]
        c.lc.check_launch_landed()
        c.wm.cached_windows.return_value = []
        c.lc.check_launch_landed()
        c.lc.on_app_windows_gone()

    def test_cedes_to_the_game_after_the_launcher_closes(self):
        c = self._launched_game()
        self._launcher_comes_and_goes(c)
        assert c.fg.is_idle()
        c.wm.cached_windows.return_value = [self._game()]
        c.lc.check_launch_landed()
        c.lc.check_awaited_launch()
        assert c.fg.current.app_id == "witcher3"
        assert c.view.hidden == 1

    def test_closing_the_game_is_not_a_launch(self):
        c = self._launched_game()
        c.wm.cached_windows.return_value = [self._game()]
        c.lc.check_launch_landed()
        c.wm.cached_windows.return_value = []
        c.lc.on_app_windows_gone()
        c.wm.cached_windows.return_value = [self._launcher()]
        c.lc.check_awaited_launch()
        assert c.fg.is_idle()


class TestLaunchRefusal:
    def _refusing(self):
        c = _make(launch_refusal=lambda _app: "not here", visible=True)
        c.am.is_running.return_value = False
        c.am.launch.return_value = True
        c.lc.on_tile_activated(AppTarget(index=0, app_id="app0", name="App"))
        return c

    def test_a_refused_app_is_not_launched(self):
        c = self._refusing()
        c.am.launch.assert_not_called()

    def test_the_refusal_is_shown(self):
        c = self._refusing()
        assert c.view.errors == ["not here"]

    def test_nothing_is_left_in_front(self):
        c = self._refusing()
        assert c.fg.is_idle()

    def test_the_desktop_keeps_the_pad(self):
        c = self._refusing()
        c.gamepad.pop_handler.assert_not_called()

    def test_an_app_that_is_not_refused_launches(self):
        c = _make(launch_refusal=lambda _app: None)
        c.am.is_running.return_value = False
        c.am.launch.return_value = True
        c.lc.on_tile_activated(AppTarget(index=0, app_id="app0", name="App"))
        c.am.launch.assert_called_once()


class TestForeignWindowsAroundTheApp:
    def _desktop_windows(self):
        return [
            Window(id="files", title="Files", pid=900, resource_class="nautilus", in_sight=True),
            Window(id="steam", title="Steam", pid=901, resource_class="steam", in_sight=True),
        ]

    def _launch(self, app):
        c = _make(apps=[app])
        c.am.is_running.return_value = False
        c.am.launch.return_value = True
        c.am.all_running_pids.return_value = []
        c.wm.cached_windows.return_value = self._desktop_windows()
        c.lc.on_tile_activated(AppTarget(index=0, app_id=app.id, name=app.name))
        return c

    @staticmethod
    def _put_away(c):
        return [call.args[0] for call in c.wm.put_away_window.call_args_list]

    def test_a_launch_puts_the_desktop_windows_away(self):
        c = self._launch(_app())
        assert self._put_away(c) == ["files", "steam"]

    def test_a_launch_through_steam_keeps_the_steam_client_in_sight(self):
        c = self._launch(_steam_game_app())
        assert self._put_away(c) == ["files"]

    def test_a_tile_that_minimizes_kasual_leaves_the_desktop_windows_alone(self):
        c = self._launch(replace(_app(), minimizes_on_launch=True))
        assert self._put_away(c) == []

    def test_a_restore_puts_the_desktop_windows_away(self):
        c = _make()
        c.am.all_running_pids.return_value = []
        c.wm.cached_windows.return_value = self._desktop_windows()
        c.lc.restore_app(AppTarget(index=0, app_id="app0", name="App"))
        assert self._put_away(c) == ["files", "steam"]

    def test_a_restore_of_a_tile_that_minimizes_kasual_withdraws_it(self):
        c = _make(apps=[replace(_app(), minimizes_on_launch=True)])
        c.lc.restore_app(AppTarget(index=0, app_id="app0", name="App"))
        assert (c.view.hidden, c.view.withdrawn) == (0, 1)
