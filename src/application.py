"""Application controller: global gamepad events steering the Desktop, the Home overlay and the tray."""

import logging
from collections.abc import Callable

from domain.catalog.target import Target
from domain.menu.entry import CLOSE_APP, RETURN_TO_APP, RETURN_TO_DESKTOP
from domain.menu.item import MenuItem
from domain.shared.event_emitter import Unsubscribe
from domain.input.gamepad_signals import GamepadSignals
from domain.lifecycle.app_control import AppControl
from domain.lifecycle.window_manager import WindowManager
from domain.shell.desktop_control import DesktopControl
from domain.shell.overlay import SectionedHomeOverlay, SectionedOverlayFactory
from domain.shell.session import SessionPolicy
from domain.shell.session_collaborators import ConnectionIndicator, SessionSound
from domain.system.actions import ActionDeps
from domain.system.action_view import make_action_confirm
from domain.system.hud import HudControl
from domain.system.runner import ActionRunner

logger = logging.getLogger(__name__)


class Application:
    def __init__(
        self,
        gamepad:         GamepadSignals,
        desktop:         DesktopControl,
        app_control:     AppControl,
        action_deps:     ActionDeps,
        tray:            ConnectionIndicator,
        wm:              WindowManager,
        overlay_factory: SectionedOverlayFactory,
        hud:             HudControl,
        sound:           SessionSound,
    ) -> None:
        self._desktop         = desktop
        self._app_control     = app_control
        self._tray            = tray
        self._wm              = wm
        self._overlay_factory = overlay_factory
        self._hud             = hud
        self._overlay: SectionedHomeOverlay | None = None
        self._session         = SessionPolicy(view=desktop, indicator=tray, sound=sound)
        self._action_runner = ActionRunner(
            action_deps, make_action_confirm(desktop.show_confirm)
        )
        self._subscriptions: list[Unsubscribe] = [
            gamepad.on_btn_mode(self._on_btn_mode),
            gamepad.on_connected(self._on_connected),
            gamepad.on_disconnected(self._on_disconnected),
        ]

    def _close_overlay(self) -> None:
        if self._overlay is not None:
            self._overlay.dispose()
            self._overlay = None

    def show_menu(self) -> None:
        if not self._desktop.is_menu_open():
            self._on_btn_mode()
        self._give_the_keyboard_to_the_menu()

    def hide_menu(self) -> None:
        if self._desktop.is_menu_open():
            self._on_btn_mode()

    def toggle_menu(self) -> None:
        if self._desktop.is_menu_open():
            self.hide_menu()
        else:
            self.show_menu()

    def _give_the_keyboard_to_the_menu(self) -> None:
        if self._overlay is not None and self._overlay.is_showing():
            self._wm.keyboard_lent_to_menu()
            self._overlay.take_keyboard()
        else:
            self._desktop.take_keyboard()

    def _on_btn_mode(self) -> None:
        if self._desktop.try_toggle_home_surface():
            return
        if self._overlay is not None:
            if self._overlay.is_showing():
                self._overlay.request_close()
                return
            self._close_overlay()
        self._desktop.dismiss_overlays()
        self._open_home_overlay()

    def _open_home_overlay(self) -> None:
        self._wm.bring_cache_up_to_date()
        current = self._app_control.current_app()
        self._overlay = self._overlay_factory.create_home_overlay()
        self._overlay.on_closed(self._on_overlay_closed)
        self._overlay.show_for_context(
            current,
            self._app_control.foreground_is_game(),
            self._hud,
            on_action=self._dispatch_home,
            on_cancel=self._back_to(current),
            set_hints=self._desktop.set_overlay_hints,
            desktop_minimized=not self._desktop.is_visible(),
            foreground_pid=self._app_control.foreground_game_pid(),
        )
        self._hand_the_hint_bar_to_the_overlay()

    def _back_to(self, current: Target | None) -> Callable[[], None] | None:
        if current is None:
            return None
        return lambda: self._app_control.restore_app(current)

    def _hand_the_hint_bar_to_the_overlay(self) -> None:
        self._desktop.begin_overlay_hints()
        self._overlay.refresh_hints()

    def _dispatch_home(self, item: MenuItem) -> None:
        if item.action == RETURN_TO_APP:
            self._app_control.restore_app(item.target)
        elif item.action == CLOSE_APP:
            self._app_control.request_close_app(item.target)
        elif item.action == RETURN_TO_DESKTOP:
            self._go_to_desktop()
        else:
            self._action_runner.run(item.action)

    def _go_to_desktop(self) -> None:
        if self._app_control.current_app() is not None:
            self._leave_the_app_for_desktop()
        else:
            self._desktop.show_desktop()

    def _leave_the_app_for_desktop(self) -> None:
        # A top-layer surface is not guaranteed to stack above an exclusive-fullscreen game.
        pid = self._app_control.foreground_pid()
        if pid is not None:
            self._wm.minimize_windows_for_pids({pid})
        self._wm.raise_self()
        self._desktop.show_desktop()

    def _on_connected(self, _evt=None) -> None:
        logger.info("Gamepad connected — surfacing the Desktop")
        self._session.gamepad_connected_changed(True, self._overlay)

    def _on_disconnected(self, _evt=None) -> None:
        logger.info("Gamepad disconnected — hiding the Desktop")
        self._session.gamepad_connected_changed(False, self._overlay)

    def _on_overlay_closed(self) -> None:
        self._close_overlay()
        self._wm.keyboard_back_from_menu()
        self._desktop.end_overlay_hints()

    def shutdown(self) -> None:
        for unsubscribe in self._subscriptions:
            unsubscribe()
        self._subscriptions.clear()
        self._close_overlay()
