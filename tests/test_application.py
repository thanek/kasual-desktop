"""Tests for the Application controller — wiring over domain ports only.

The controller is pure wiring (no Qt): it subscribes to the gamepad through the
`GamepadSignals` port, creates overlays through the `SectionedOverlayFactory`
port, and routes activated menu items. Here we drive it entirely over fakes.
"""

from unittest.mock import MagicMock

from application import Application
from domain.shared.event_emitter import EventEmitter
from domain.input.gamepad_events import (
    BtnModePressed, GamepadConnected, GamepadDisconnected,
)
from domain.menu.entry import CLOSE_APP, RETURN_TO_APP, RETURN_TO_DESKTOP
from domain.menu.item import MenuItem
from domain.system.actions import ActionDeps, HIDE_DESKTOP
from domain.system.hud import HUD_OFF, HudLevel
from domain.catalog.app import App


# ── Fakes ────────────────────────────────────────────────────────────────────

class FakeGamepad:
    """GamepadSignals port over real EventEmitters, with fire helpers."""

    def __init__(self):
        self._btn_mode = EventEmitter[BtnModePressed]()
        self._connected = EventEmitter[GamepadConnected]()
        self._disconnected = EventEmitter[GamepadDisconnected]()

    def on_btn_mode(self, handler):
        return self._btn_mode.subscribe(lambda _evt: handler())

    def on_connected(self, handler):
        return self._connected.subscribe(handler)

    def on_disconnected(self, handler):
        return self._disconnected.subscribe(handler)

    # test drivers
    def fire_btn_mode(self):
        self._btn_mode.emit(BtnModePressed())

    def fire_connected(self):
        self._connected.emit(GamepadConnected())

    def fire_disconnected(self):
        self._disconnected.emit(GamepadDisconnected())


class FakeOverlay:
    """SectionedHomeOverlay port — records the lifecycle the controller drives."""

    def __init__(self):
        self.shown_with = None
        self._showing = False
        self.closed_handler = None
        self.disposed = False
        self.on_cancel = None
        self.keyboard_taken = 0

    def show_for_context(self, foreground, foreground_is_game, hud,
                         on_action, on_cancel, set_hints, desktop_minimized=False,
                         foreground_pid=None):
        self.shown_with = (foreground, on_action, on_cancel)
        self.shown_pid = foreground_pid
        self.on_action = on_action
        self.on_cancel = on_cancel
        self._showing = True

    def hide_overlay(self):
        # Mirror the real HomeOverlay: hiding emits `closed` (no-op if already
        # hidden), which the controller listens to via on_closed().
        if not self._showing:
            return
        self._showing = False
        if self.closed_handler is not None:
            self.closed_handler()

    def request_close(self):
        # The user dismiss: hide (emit closed) then return to the app, like B —
        # mirrors HomeSurface.request_close routing through the menu's own cancel.
        if not self._showing:
            return
        self.hide_overlay()
        if self.on_cancel is not None:
            self.on_cancel()

    def is_showing(self):
        return self._showing

    def take_keyboard(self):
        self.keyboard_taken += 1

    def on_closed(self, handler):
        self.closed_handler = handler
        return lambda: None

    def dispose(self):
        self.disposed = True

    def refresh_hints(self):
        pass


class FakeOverlayFactory:
    def __init__(self):
        self.created: list[FakeOverlay] = []

    def create_home_overlay(self):
        overlay = FakeOverlay()
        self.created.append(overlay)
        return overlay


class FakeDesktop:
    """Plays DesktopControl, SessionView and DesktopShell for the controller."""

    def __init__(self, current=None, foreground=None, game_pid=None):
        self._current = current
        self._foreground = foreground
        self._game_pid = game_pid
        self.restored: list = []
        self.closed: list = []
        self.show_desktop_calls = 0
        self.resumed = 0
        self.hidden = 0
        self.paused = 0
        self.dismiss_overlays_calls = 0
        self.overlay_hints: list = []   # True on begin, False on end
        self.menu_open = False
        self.keyboard_taken = 0

    # DesktopControl
    def current_app(self):
        return self._current

    def restore_app(self, target):
        self.restored.append(target)

    def request_close_app(self, target):
        self.closed.append(target)

    def show_desktop(self):
        self.show_desktop_calls += 1

    def is_visible(self):
        return getattr(self, "_visible", True)

    def take_keyboard(self):
        self.keyboard_taken += 1

    def is_menu_open(self):
        return self.menu_open

    def try_toggle_home_surface(self):
        # No persistent Home surface in these controller tests: BTN_MODE always
        # falls through to the map-on-demand overlay path.
        return getattr(self, "_home_surface_handled", False)

    def dismiss_overlays(self):
        self.dismiss_overlays_calls += 1

    def begin_overlay_hints(self):
        self.overlay_hints.append(True)

    def end_overlay_hints(self):
        self.overlay_hints.append(False)

    def set_overlay_hints(self, hints):
        self.pushed_hints = hints

    def foreground_pid(self):
        return self._foreground

    def foreground_game_pid(self):
        return self._game_pid

    def foreground_is_game(self):
        return getattr(self, "_is_game", False)

    def show_confirm(self, question, on_confirmed, on_cancelled=None):
        on_confirmed()

    # SessionView
    def resume(self):
        self.resumed += 1

    def withdraw(self):
        self.hidden += 1

    # DesktopShell (system-action effects)
    def pause(self):
        self.paused += 1


class FakeWM:
    def __init__(self):
        self.minimized: list = []
        self.raised: list = []
        self.keyboard_moves: list[str] = []
        self.refreshed_blocking = 0

    def minimize_windows_for_pids(self, pids):
        self.minimized.append(pids)

    def raise_self(self):
        self.raised.append("self")

    def keyboard_lent_to_menu(self):
        self.keyboard_moves.append("lent")

    def keyboard_back_from_menu(self):
        self.keyboard_moves.append("back")

    def bring_cache_up_to_date(self):
        self.refreshed_blocking += 1


class FakeTray:
    def __init__(self):
        self.states: list[bool] = []

    def set_connected(self, connected):
        self.states.append(connected)


class FakePower:
    def suspend(self): ...
    def reboot(self): ...
    def poweroff(self): ...


class FakeHud:
    def __init__(self, available=False):
        self.available = available
        self.current = HudLevel(HUD_OFF, 4)

    def is_available(self): return self.available
    def level(self): return self.current
    def set_level(self, level): self.current = level


def make_app(desktop=None, gamepad=None, factory=None, tray=None, wm=None, hud=None):
    desktop = desktop or FakeDesktop()
    gamepad = gamepad or FakeGamepad()
    factory = factory or FakeOverlayFactory()
    tray = tray or FakeTray()
    wm = wm or FakeWM()
    hud = hud or FakeHud()
    controller = Application(
        gamepad=gamepad,
        desktop=desktop,
        app_control=desktop,
        action_deps=ActionDeps(desktop=desktop, power=FakePower()),
        tray=tray,
        wm=wm,
        overlay_factory=factory,
        hud=hud,
        sound=MagicMock(),
    )
    return controller, desktop, gamepad, factory, tray, wm


# ── BTN_MODE → overlay lifecycle ─────────────────────────────────────────────

class TestBtnModeOverlay:
    def test_press_creates_and_shows_overlay(self):
        controller, _, gamepad, factory, _, _ = make_app()
        gamepad.fire_btn_mode()
        assert len(factory.created) == 1
        overlay = factory.created[0]
        assert overlay.is_showing()
        items, on_select, _ = overlay.shown_with
        assert on_select == controller._dispatch_home

    def test_overlay_names_the_window_that_took_focus_since_the_last_poll(self):
        desktop = FakeDesktop(current="Steam")

        class WindowListCatchingUp(FakeWM):
            def bring_cache_up_to_date(self):
                desktop._current = "The Witcher 3"

        _, _, gamepad, factory, _, _ = make_app(desktop=desktop, wm=WindowListCatchingUp())
        gamepad.fire_btn_mode()
        foreground, _, _ = factory.created[0].shown_with
        assert foreground == "The Witcher 3"

    def test_overlay_is_told_which_process_the_game_renders_through(self):
        """The HUD toggle is offered only where the HUD is loaded into that
        process, so an overlay opened without it silently loses the card."""
        _, _, gamepad, factory, _, _ = make_app(desktop=FakeDesktop(game_pid=4242))
        gamepad.fire_btn_mode()
        assert factory.created[0].shown_pid == 4242

    def test_second_press_while_showing_hides(self):
        _, _, gamepad, factory, _, _ = make_app()
        gamepad.fire_btn_mode()   # show
        gamepad.fire_btn_mode()   # toggle off
        assert len(factory.created) == 1
        assert not factory.created[0].is_showing()

    def test_toggle_off_over_an_app_returns_to_it(self):
        # A user dismiss via BTN_MODE is the same close as B: it returns to the
        # running app, so every dismiss gesture behaves identically.
        app = App(name="Steam", command="steam")
        _, desktop, gamepad, factory, _, _ = make_app(desktop=FakeDesktop(current=app))
        gamepad.fire_btn_mode()   # show over Steam
        gamepad.fire_btn_mode()   # toggle off → back to Steam
        assert desktop.restored == [app]

    def test_press_after_hide_disposes_old_and_creates_fresh(self):
        _, _, gamepad, factory, _, _ = make_app()
        gamepad.fire_btn_mode()   # show #0
        gamepad.fire_btn_mode()   # hide #0
        gamepad.fire_btn_mode()   # fresh #1
        assert len(factory.created) == 2
        assert factory.created[0].disposed
        assert factory.created[1].is_showing()

    def test_cancel_restores_app_when_one_is_foreground(self):
        app = App(name="Steam", command="steam")
        desktop = FakeDesktop(current=app)
        _, desktop, gamepad, factory, _, _ = make_app(desktop=desktop)
        gamepad.fire_btn_mode()
        _, _, on_cancel = factory.created[0].shown_with
        assert on_cancel is not None
        on_cancel()
        assert desktop.restored == [app]

    def test_cancel_is_none_on_bare_desktop(self):
        _, _, gamepad, factory, _, _ = make_app(desktop=FakeDesktop(current=None))
        gamepad.fire_btn_mode()
        _, _, on_cancel = factory.created[0].shown_with
        assert on_cancel is None

    def test_raising_overlay_dismisses_other_overlays(self):
        # A fresh Home Overlay supersedes any volume/brightness/etc. overlay on
        # screen: it dismisses them (cancelling their action) before showing.
        _, desktop, gamepad, _, _, _ = make_app()
        gamepad.fire_btn_mode()
        assert desktop.dismiss_overlays_calls == 1

    def test_toggle_off_does_not_dismiss_other_overlays(self):
        # Hiding an already-showing Home Overlay is a toggle, not a fresh raise,
        # so it leaves the other overlays alone.
        _, desktop, gamepad, _, _, _ = make_app()
        gamepad.fire_btn_mode()   # show (dismiss #1)
        gamepad.fire_btn_mode()   # toggle off
        assert desktop.dismiss_overlays_calls == 1

    def test_opening_overlay_switches_hint_bar_to_overlay_menu(self):
        # The standalone hint bar swaps to the overlay-menu controls on open.
        _, desktop, gamepad, _, _, _ = make_app()
        gamepad.fire_btn_mode()
        assert desktop.overlay_hints[-1] is True

    def test_closing_overlay_restores_screen_hints(self):
        # Closing the overlay tells the Desktop to restore its own screen hints.
        _, desktop, gamepad, _, _, _ = make_app()
        gamepad.fire_btn_mode()   # open  → overlay hints
        gamepad.fire_btn_mode()   # close → screen hints
        assert desktop.overlay_hints[-1] is False


class TestMenuOnRequest:
    def test_show_opens_a_closed_menu(self):
        controller, _, _, factory, _, _ = make_app()
        controller.show_menu()
        assert factory.created[0].is_showing()

    def test_show_leaves_an_open_menu_alone(self):
        controller, desktop, _, factory, _, _ = make_app()
        controller.show_menu()
        desktop.menu_open = True
        controller.show_menu()
        assert len(factory.created) == 1
        assert factory.created[0].is_showing()

    def test_hide_closes_an_open_menu_and_returns_to_the_app(self):
        app = App(name="Steam", command="steam")
        controller, desktop, _, factory, _, _ = make_app(desktop=FakeDesktop(current=app))
        controller.show_menu()
        desktop.menu_open = True
        controller.hide_menu()
        assert not factory.created[0].is_showing()
        assert desktop.restored == [app]

    def test_hide_does_not_open_a_closed_menu(self):
        controller, _, _, factory, _, _ = make_app()
        controller.hide_menu()
        assert factory.created == []

    def test_toggle_opens_then_closes(self):
        controller, desktop, _, factory, _, _ = make_app()
        controller.toggle_menu()
        assert factory.created[0].is_showing()
        desktop.menu_open = True
        controller.toggle_menu()
        assert not factory.created[0].is_showing()

    def test_a_menu_opened_on_request_takes_the_keyboard(self):
        for open_menu in ("show_menu", "toggle_menu"):
            controller, desktop, _, factory, _, _ = make_app()
            getattr(controller, open_menu)()
            assert factory.created[0].keyboard_taken == 1
            assert desktop.keyboard_taken == 0

    def test_the_window_manager_knows_while_the_menu_has_the_keyboard(self):
        controller, desktop, _, _, _, wm = make_app()
        controller.show_menu()
        assert wm.keyboard_moves == ["lent"]
        desktop.menu_open = True
        controller.hide_menu()
        assert wm.keyboard_moves == ["lent", "back"]

    def test_show_gives_the_keyboard_to_a_menu_the_pad_opened(self):
        controller, desktop, gamepad, factory, _, _ = make_app()
        gamepad.fire_btn_mode()
        desktop.menu_open = True
        controller.show_menu()
        assert factory.created[0].keyboard_taken == 1

    def test_the_pad_leaves_the_keyboard_with_the_app(self):
        _, desktop, gamepad, factory, _, _ = make_app()
        gamepad.fire_btn_mode()
        assert factory.created[0].keyboard_taken == 0
        assert desktop.keyboard_taken == 0

    def test_in_the_home_view_the_desktop_takes_the_keyboard(self):
        desktop = FakeDesktop()
        desktop._home_surface_handled = True
        controller, _, _, factory, _, _ = make_app(desktop=desktop)
        controller.show_menu()
        assert factory.created == []
        assert desktop.keyboard_taken == 1


# ── _dispatch_home routing ───────────────────────────────────────────────────

class TestDispatchHome:
    def test_return_to_app_restores(self):
        controller, desktop, *_ = make_app()
        target = App(name="X", command="x")
        controller._dispatch_home(MenuItem("X", RETURN_TO_APP, target=target))
        assert desktop.restored == [target]

    def test_close_app_requests_close(self):
        controller, desktop, *_ = make_app()
        target = App(name="X", command="x")
        controller._dispatch_home(MenuItem("X", CLOSE_APP, target=target))
        assert desktop.closed == [target]

    def test_return_to_desktop_from_bare_desktop_just_shows(self):
        controller, desktop, _, _, _, wm = make_app(desktop=FakeDesktop(current=None))
        controller._dispatch_home(MenuItem("D", RETURN_TO_DESKTOP))
        assert desktop.show_desktop_calls == 1
        assert wm.minimized == []   # nothing to leave

    def test_return_to_desktop_from_app_minimizes_and_raises(self):
        desktop = FakeDesktop(current=App(name="X", command="x"), foreground=4242)
        controller, desktop, _, _, _, wm = make_app(desktop=desktop)
        controller._dispatch_home(MenuItem("D", RETURN_TO_DESKTOP))
        assert wm.minimized == [{4242}]
        assert wm.raised      # raised KD by its own pid
        assert desktop.show_desktop_calls == 1

    def test_system_action_runs_effect(self):
        controller, desktop, *_ = make_app()
        controller._dispatch_home(MenuItem("Minimize", HIDE_DESKTOP))
        assert desktop.paused == 1


# ── connect / disconnect → session policy ────────────────────────────────────

class TestConnection:
    def test_connected_resumes_and_flags_tray(self):
        _, desktop, gamepad, _, tray, _ = make_app()
        gamepad.fire_connected()
        assert desktop.resumed == 1
        assert tray.states == [True]

    def test_disconnected_hides_and_flags_tray(self):
        _, desktop, gamepad, _, tray, _ = make_app()
        gamepad.fire_disconnected()
        assert desktop.hidden == 1
        assert tray.states == [False]

    def test_disconnect_dismisses_open_overlay(self):
        _, _, gamepad, factory, _, _ = make_app()
        gamepad.fire_btn_mode()             # overlay open
        gamepad.fire_disconnected()
        assert not factory.created[0].is_showing()


# ── shutdown ─────────────────────────────────────────────────────────────────

class TestShutdown:
    def test_unsubscribes_from_gamepad(self):
        controller, _, gamepad, factory, _, _ = make_app()
        controller.shutdown()
        gamepad.fire_btn_mode()
        assert factory.created == []   # no longer reacting

    def test_disposes_open_overlay(self):
        controller, _, gamepad, factory, _, _ = make_app()
        gamepad.fire_btn_mode()
        controller.shutdown()
        assert factory.created[0].disposed
