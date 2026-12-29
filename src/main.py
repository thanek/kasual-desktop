import logging
import os
import sys
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))

if sys.argv[1:] == ["--version"]:
    from version import get_version
    print(f"Kasual Desktop {get_version()}")
    sys.exit(0)

from infrastructure.common.remote_commands import is_remote_command
if is_remote_command(sys.argv[1:]):
    from infrastructure.linux.desktop_remote import tell_running_desktop
    sys.exit(tell_running_desktop(sys.argv[1]))

from infrastructure.linux.backend import CompositorBackend, backend_for
from infrastructure.linux.compositor import Compositor, detect_compositor
from infrastructure.linux.x11_session import in_an_x11_session, let_qt_draw_on_x11

COMPOSITOR = detect_compositor()
BACKEND = backend_for(COMPOSITOR)
# Before QApplication; naming an integration Qt cannot load leaves every window unmapped.
LAYER_SHELL = BACKEND.layer_shell_available()
if LAYER_SHELL:
    os.environ.setdefault("QT_WAYLAND_SHELL_INTEGRATION", "layer-shell")

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QGuiApplication, QPixmap
from PyQt6.QtWidgets import QApplication

from version import get_version, test_api_enabled
from session import (
    build_controller, build_tray, draw_the_controls_in_hand, draw_the_menu_shortcut,
    expire_popups_while_a_gamepad_drives,
    first_run_switches, follow_chosen_display, greeted_show, hide_idle_pointer_while_a_gamepad_drives,
    minimize_if_visible, no_screensaver_while_shown, offer_background_hint, quit_once_answered,
    run_onboarding_or_start, setup_logging, sound_follows_kasual, start_once_running_stop_on_quit,
    still_frame_of, tell_about_new_versions, update_watch, wire_notification_badge,
)
from look import (
    appearance_settings, background_sound, frost_what_lies_behind, wear_the_chosen_look,
)
from infrastructure.common.audio.feedback import SoundFeedback
from infrastructure.common.single_instance import SingleInstanceGuard
from infrastructure.linux.apps_channel import AppsChannel
from infrastructure.linux.input.gamepad_watcher import GamepadWatcher
from infrastructure.common.qt.desktop import (
    Desktop, GamepadAccessCheck, LaunchPolicy, ProcessFacts, TileStores, TransitionFactories, build_desktop,
)
from infrastructure.common.qt.desktop.cede_depth import CedeDepthWatcher
from infrastructure.common.qt.desktop.deferred_hide import DeferredHide
from infrastructure.common.qt.desktop.deferred_show import DeferredShow
from infrastructure.common.qt.cursor_auto_hide import CursorAutoHide
from infrastructure.common.qt.ui.keyboard_pad import KeyboardPad
from infrastructure.common.qt.gui_thread import GuiThread
from infrastructure.common.qt.icons import install_bundled_fontawesome5
from infrastructure.common.catalog.app_config import (
    DesktopAppProvisioning, DesktopTileSettingsStore, DesktopTileOrderStore,
    load_apps,
)
from infrastructure.linux.autostart import launcher_for
from infrastructure.linux.catalog.app_discovery import WhichAppDiscovery
from infrastructure.linux.catalog.app_pinning import DesktopAppPinning
from infrastructure.linux.catalog.installed_apps import XdgInstalledApps
from infrastructure.linux.catalog.game_libraries import heroic_library, steam_library
from infrastructure.linux.catalog.lutris_library import LutrisLibrary
from domain.provisioning.provisioning import Provisioning
from domain.provisioning.add_apps import AppAdder
from domain.input_access.recipes import all_recipes as input_access_recipes
from domain.input_access.requirement import GamepadAccess
from domain.setup.gate import SetupGate
from domain.setup.readiness import SetupReadiness
from infrastructure.common.qt.overlays.info_dialog import InfoDialog
from infrastructure.common.qt.overlays.setup_overlay import QtSetupView
from infrastructure.linux.input.access import RULE_FILE, LinuxDeviceAccess
from infrastructure.linux.system_facts import LinuxSystemFacts
from infrastructure.linux.catalog.app_manager import AppManager
from infrastructure.linux.proc import is_game_pid, is_process_running, parent_pid, process_group
from infrastructure.linux.log.log_viewer_launcher import LogViewerLauncher
from infrastructure.linux.power.power import SystemdPowerControl
from infrastructure.linux.audio.qt_multimedia_env import apply_qt_multimedia_overrides
from domain.system.silenced_power import SilencedPowerControl
from infrastructure.linux.audio.outputs import PactlAudioOutputs
from infrastructure.linux.audio.volume import PactlVolumeControl
from infrastructure.linux.display.brightness import select_brightness_control
from infrastructure.linux.display.screensaver import ScreenSaverInhibitor
from infrastructure.common.qt.scheduler import QtScheduler
from infrastructure.linux.hud.mangohud import MangoHudControl
from domain.system.hud import hud_launch_env
from domain.catalog.web_kiosk import kiosk_launch_env
from domain.input.steam_input import steam_input_launch_env
from domain.lifecycle.launch_refusal import web_kiosk_needs_a_firefox_for_the_pad
from domain.lifecycle.prompts import LocalizedPrompts
from infrastructure.linux.firefox import firefox_cannot_load_the_pad_extension, pad_extension_for_the_profile
from infrastructure.linux.notifications.notifications import FreedesktopNotificationMonitor
from infrastructure.linux.notifications.notifier import FreedesktopNotifier
from infrastructure.linux.network.network_manager import NMNetworkControl, NMNetworkMonitor
from domain.notifications.center import NotificationCenter
from domain.notifications.popups import NotificationPopups
from infrastructure.common.catalog.preferences import (
    DesktopClockPreference,
    DesktopInterfaceSizePreference,
    DesktopLibraryPreference,
    DesktopLibraryShortcutPreference,
    DesktopPowerPreference,
    DesktopRecallShortcutPreference,
)
from domain.shell.desktop_control import DesktopControl
from infrastructure.common.qt.i18n import install_translations
from infrastructure.common.lifecycle.settings_bookmark import EnvironmentSettingsBookmark
from infrastructure.linux.quit_signals import QuitOnSignals
from infrastructure.linux.restart_curtain import RestartCurtain
from infrastructure.linux.session_restart import ExecSessionRestart, replace_this_process
from infrastructure.linux.desktop_remote import DesktopRemote, show_running_desktop
from domain.display.launched_apps_screen import LaunchedAppsFollowKasual
from domain.display.relaunch import AnnouncedRelaunch
from domain.display.rescale import RescaleWhenIdle
from domain.display.selection import DisplaySelection
from domain.appearance.interface_size import InterfaceSizeSelection
from domain.provisioning.library_arrangement import LibraryArrangement
from domain.provisioning.recommended_apps import RecommendedApps
from domain.input.recall_shortcut import RecallShortcut
from domain.system.clock_display import ClockDisplay
from infrastructure.common.qt.ui import top_surface
from infrastructure.common.qt.ui.screen_watcher import ScreenWatcher
from infrastructure.common.qt.ui.theme import Theme
from infrastructure.common.qt.ui.tv_scaling import (
    kasual_desktop_scale_is_stale, scale_to_the_screens,
)
from infrastructure.common.qt.ui.wallpaper_snapshot import runtime_folder, save_wallpaper_snapshot
from infrastructure.linux.appearance_portal import PortalAppearance

logger = logging.getLogger(__name__)


def _extension_gate(app, gamepad, feedback) -> SetupGate | None:
    if COMPOSITOR is not Compositor.GNOME:
        return None
    from domain.preflight.extension import ENABLE, LOG_OUT, HelperExtension
    from domain.preflight.extension_recipes import all_recipes
    from infrastructure.gnome.extension import (
        GnomeExtensionActivator, GnomeExtensionProbe,
    )
    from infrastructure.gnome.helper import EXTENSION_UUID
    from infrastructure.gnome.session import GnomeSessionEnder

    activator = GnomeExtensionActivator()
    return SetupGate(
        SetupReadiness(
            HelperExtension(GnomeExtensionProbe()),
            LinuxSystemFacts(),
            all_recipes(EXTENSION_UUID, "GNOME"),
        ),
        QtSetupView(gamepad, feedback),
        remedies={ENABLE: activator.enable,
                  LOG_OUT: GnomeSessionEnder().log_out},
        on_abort=app.quit,
    )


def _layer_shell_gate(view) -> SetupGate | None:
    gnome_extension_places_windows = COMPOSITOR is Compositor.GNOME
    x11_or_offscreen_places_windows = QGuiApplication.platformName() != "wayland"
    if LAYER_SHELL or gnome_extension_places_windows or x11_or_offscreen_places_windows:
        return None
    from domain.preflight.layer_shell import LayerShellSurfaces
    from domain.preflight.layer_shell_recipes import all_recipes

    return SetupGate(
        SetupReadiness(
            LayerShellSurfaces(BACKEND.layer_shell_available),
            LinuxSystemFacts(),
            all_recipes(),
        ),
        view,
    )


def _hud_setup(hud: MangoHudControl) -> SetupReadiness:
    from domain.system.hud_setup import HudInSession
    from domain.system.hud_setup_recipes import all_recipes
    from infrastructure.linux.hud.mangohud import MangoHudSession

    return SetupReadiness(HudInSession(MangoHudSession(), hud), LinuxSystemFacts(), all_recipes())


def _catch_up_with_the_extension(theme: Theme, displays: DisplaySelection) -> None:
    if COMPOSITOR is Compositor.GNOME:
        frost_what_lies_behind(theme, BACKEND.backdrop)
        displays.settle()


def _gamepad_access_gate(view) -> SetupGate:
    rule_source = Path(__file__).parent.parent / "packaging" / RULE_FILE
    return SetupGate(
        SetupReadiness(
            GamepadAccess(LinuxDeviceAccess()),
            LinuxSystemFacts(),
            input_access_recipes(str(rule_source)),
        ),
        view,
    )


def _create_application(version: str, install_root: Path,
                        interface_size: InterfaceSizeSelection) -> QApplication:
    apply_qt_multimedia_overrides()
    app = QApplication(sys.argv)
    app.setApplicationName("Kasual Desktop")
    # The app_id the GNOME helper extension pins by, and the .desktop the compositor associates.
    app.setDesktopFileName("kasual-desktop")
    app.setApplicationVersion(version)
    app.setQuitOnLastWindowClosed(False)
    top_surface.use(BACKEND.overlay_surfaces())
    scale_to_the_screens(app, interface_size.worn_tile_share, replace_this_process)
    CursorAutoHide(app)
    install_translations(app, str(install_root / "locale"))
    return app


def _quit_if_already_running(app: QApplication, log_file: Path) -> SingleInstanceGuard:
    guard = SingleInstanceGuard(log_file.parent, show_running_desktop, FreedesktopNotifier())
    if not guard.try_lock():
        sys.exit(0)
    app.aboutToQuit.connect(guard.release)
    return guard


def _app_adder(provisioning: DesktopAppProvisioning, provisioning_uc: Provisioning) -> AppAdder:
    libraries = [RecommendedApps(provisioning_uc), steam_library(), heroic_library(), LutrisLibrary()]
    arrangement = LibraryArrangement(
        DesktopLibraryPreference(), [library.launcher for library in libraries])
    return AppAdder(XdgInstalledApps(), provisioning, libraries=libraries,
                    arrangement=arrangement)


def _keep_launched_apps_on_kasual_screen(app: QApplication, process_manager: AppManager) -> None:
    primary = BACKEND.primary_display()
    if primary is None:
        return
    primary.reclaim()
    launched_apps = LaunchedAppsFollowKasual(process_manager, primary, QtScheduler())
    app.aboutToQuit.connect(launched_apps.release)


def _rescale_when_idle(app: QApplication, interface_size: InterfaceSizeSelection,
                       process_manager: AppManager, relaunch: AnnouncedRelaunch) -> None:
    rescale = RescaleWhenIdle(
        lambda: kasual_desktop_scale_is_stale(app, interface_size.worn_tile_share),
        process_manager, relaunch)
    ScreenWatcher(rescale.rescale_if_needed, parent=app)


def _notification_popups(app: QApplication, gamepad: GamepadWatcher) -> NotificationPopups:
    popups = BACKEND.notification_popups()
    expire_popups_while_a_gamepad_drives(gamepad, popups)
    start_once_running_stop_on_quit(app, popups)
    return popups


def _transition_factories() -> TransitionFactories:
    return TransitionFactories(
        hide=lambda wm, pm, on_cede, on_hide: DeferredHide(wm, pm, on_cede=on_cede, on_hide=on_hide),
        show=lambda wm, pm, on_show: DeferredShow(wm, pm, on_show=on_show),
        cede_depth=lambda wm, pm, on_sink, on_reveal: CedeDepthWatcher(
            wm, pm, on_sink=on_sink, on_reveal=on_reveal),
    )


def _launch_policy(hud: MangoHudControl, wallpaper_in_sight: Callable[[], QPixmap]) -> LaunchPolicy:
    def save_wallpaper() -> str | None:
        return save_wallpaper_snapshot(wallpaper_in_sight(), runtime_folder())

    return LaunchPolicy(
        env=lambda app: {
            **hud_launch_env(hud, app),
            **steam_input_launch_env(app),
            **kiosk_launch_env(app.kiosk_window_class, save_wallpaper, pad_extension_for_the_profile),
        },
        refusal=web_kiosk_needs_a_firefox_for_the_pad(
            firefox_cannot_load_the_pad_extension, LocalizedPrompts()),
    )


def _show_network_status(app: QApplication, desktop: Desktop) -> None:
    network_monitor = NMNetworkMonitor(parent=app)
    network_monitor.on_changed(desktop.update_network_status)
    desktop.update_network_status(network_monitor.current())


def _pass_gates_then(gates: list[Callable[[], SetupGate | None]], start: Callable[[], None]) -> None:
    if not gates:
        start()
        return
    gate = gates[0]()
    rest = lambda: _pass_gates_then(gates[1:], start)
    if gate is None:
        rest()
    else:
        gate.ensure(rest)


def _say_that_wayland_is_needed(version: str, install_root: Path, log_file: Path,
                                interface_size: InterfaceSizeSelection) -> None:
    logger.error("Kasual Desktop works only on Wayland, and this is an X11 session")
    let_qt_draw_on_x11(os.environ)
    app = _create_application(version, install_root, interface_size)
    QuitOnSignals(app)
    single_instance_lock_held_while_running = _quit_if_already_running(app, log_file)  # noqa: F841
    install_bundled_fontawesome5()
    wear_the_chosen_look(app, BACKEND.look_family, PortalAppearance(parent=app), CompositorBackend().backdrop)
    gamepad = GamepadWatcher()
    KeyboardPad(gamepad, app)
    feedback = SoundFeedback()
    dialog = InfoDialog(LocalizedPrompts().needs_a_wayland_session(), app.quit, gamepad, feedback)
    dialog.activateWindow()
    QTimer.singleShot(0, feedback.init)
    app.exec()


def main() -> None:
    log_file = setup_logging(Path.home() / ".local" / "cache" / "kasual")
    version = get_version()
    logger.info("Running Kasual Desktop %s", version)
    logger.info("Detected compositor: %s", COMPOSITOR.value)

    install_root = Path(__file__).parent.parent
    interface_size = InterfaceSizeSelection(DesktopInterfaceSizePreference())
    if in_an_x11_session():
        _say_that_wayland_is_needed(version, install_root, log_file, interface_size)
        sys.exit(1)
    app = _create_application(version, install_root, interface_size)
    QuitOnSignals(app)
    single_instance_lock_held_while_running = _quit_if_already_running(app, log_file)  # noqa: F841
    install_bundled_fontawesome5()
    look = wear_the_chosen_look(app, BACKEND.look_family, PortalAppearance(parent=app), BACKEND.backdrop)

    restart_curtain = RestartCurtain(Path(__file__).parent / "restart_curtain_main.py")
    session_restart = ExecSessionRestart(app, restart_curtain.draw)
    settings_bookmark = EnvironmentSettingsBookmark()
    settings_place_before_restart = settings_bookmark.take()
    relaunch = AnnouncedRelaunch(FreedesktopNotifier(), QtScheduler(), session_restart)
    display_selection = follow_chosen_display(app, BACKEND.display_placement(relaunch))

    recall_shortcut = RecallShortcut(DesktopRecallShortcutPreference())
    gamepad = GamepadWatcher(recall_shortcut)
    keyboard = KeyboardPad(gamepad, app)
    gamepad.on_activity(BACKEND.screensaver_waker().poke)
    hide_idle_pointer_while_a_gamepad_drives(app, gamepad, BACKEND.pointer_hiding())
    feedback = SoundFeedback()

    autostart = BACKEND.autostart(launcher_for(install_root))
    updates = update_watch(version)
    provisioning = DesktopAppProvisioning()
    provisioning_uc = Provisioning(
        provisioning, WhichAppDiscovery(on_gui_thread=GuiThread().call), bundled_base=str(install_root),
    )
    app_adder = _app_adder(provisioning, provisioning_uc)
    gamepad_access_view = QtSetupView(gamepad, feedback)
    gamepad_access = _gamepad_access_gate(gamepad_access_view)

    def start_session() -> DesktopControl:
        apps = load_apps()
        logger.info("Loaded %d apps", len(apps))

        wm = BACKEND.window_manager()
        power = SilencedPowerControl(SystemdPowerControl(), feedback, QtScheduler())
        notification_center = NotificationCenter()
        # Parented to app: as a local it would be collected before its deferred start.
        notification_monitor = FreedesktopNotificationMonitor(parent=app)
        notification_monitor.on_notification(notification_center.record)

        audio_outputs = PactlAudioOutputs()
        kasual_output = sound_follows_kasual(app, gamepad, audio_outputs)
        hud = MangoHudControl()
        process_manager = AppManager()
        _keep_launched_apps_on_kasual_screen(app, process_manager)
        _rescale_when_idle(app, interface_size, process_manager, relaunch)

        def ask_to_restart(question: str, agreed: Callable[[], None]) -> None:
            desktop.show_confirm(question, agreed)

        appearance = appearance_settings(
            look, interface_size, BACKEND.system_wallpaper(), session_restart, ask_to_restart,
            settings_bookmark)
        wallpaper = appearance.wallpaper
        sound = background_sound()
        desktop = build_desktop(
            apps=apps, gamepad=gamepad, window_manager=wm,
            wallpaper=wallpaper, feedback=feedback,
            volume=PactlVolumeControl(), brightness=select_brightness_control(),
            power=power, scheduler=QtScheduler(),
            process_manager=process_manager, notifications=notification_center,
            notification_popups=_notification_popups(app, gamepad),
            network_control=NMNetworkControl(),
            displays=display_selection,
            audio_outputs=audio_outputs,
            audio_output=kasual_output,
            autostart=autostart,
            appearance_settings=appearance,
            background_sound=sound,
            tile_stores=TileStores(order=DesktopTileOrderStore(),
                                   settings=DesktopTileSettingsStore(),
                                   pinning=DesktopAppPinning()),
            surface=BACKEND.desktop_surface(),
            process_facts=ProcessFacts(parent_of=parent_pid, group_of=process_group,
                                       runs=is_process_running,
                                       is_game_pid=is_game_pid),
            app_adder=app_adder,
            gamepad_access=GamepadAccessCheck(gamepad_access, gamepad_access_view),
            power_preference=DesktopPowerPreference(),
            launch_policy=_launch_policy(hud, lambda: desktop.wallpaper_in_sight()),
            hud_setup=_hud_setup(hud),
            clock=ClockDisplay(DesktopClockPreference()),
            recall_shortcut=recall_shortcut,
            library_shortcut_preference=DesktopLibraryShortcutPreference(),
            updates=updates,
            transition_factories=_transition_factories(),
        )
        restart_curtain.draw_from(lambda: still_frame_of(desktop))
        wallpaper.on_change(desktop.wear_wallpaper)
        sound.on_change(desktop.hear_background_sound)
        keyboard.let_escape_mean(desktop.escape_meaning)
        wire_notification_badge(notification_monitor, desktop)
        tell_about_new_versions(app, updates, notification_center, desktop)
        BACKEND.let_launched_windows_follow_kasual(wm, desktop.is_paused, app)
        no_screensaver_while_shown(app, desktop, ScreenSaverInhibitor())
        _show_network_status(app, desktop)

        log_viewer = LogViewerLauncher(
            log_file=str(log_file),
            entry=Path(__file__).parent / "log_viewer_main.py",
        )
        tray = build_tray(
            feedback=feedback, desktop=desktop, log_viewer=log_viewer,
            version=version, gamepad=gamepad, displays=display_selection,
            quit_fn=app.quit, icon_for=BACKEND.tray_icon_source(),
        )
        controller = build_controller(
            gamepad=gamepad, desktop=desktop, tray=tray, wm=wm,
            power=power, hud=hud, sound=kasual_output,
        )
        DesktopRemote(show=greeted_show(feedback, desktop),
                      hide=minimize_if_visible(desktop),
                      show_menu=controller.show_menu, hide_menu=controller.hide_menu,
                      toggle_menu=controller.toggle_menu,
                      quit=quit_once_answered(app), parent=app)

        draw_the_controls_in_hand(gamepad, keyboard, desktop, pad_connected=gamepad.is_connected())
        draw_the_menu_shortcut(gamepad, desktop)
        apps_channel = AppsChannel(
            gamepad.on_app_frame, gamepad.on_connected, gamepad.on_pad_holder_changed,
            desktop.app_control.foreground_pid, process_manager.all_running_pids, parent_pid,
            parent=app, on_hints_changed=desktop.refresh_app_hints,
            on_keys_used=keyboard.used_in_the_app_in_front,
        )
        desktop.follow_app_hints(apps_channel.hints_in_front)

        if test_api_enabled():
            from infrastructure.linux.introspection import ShellIntrospectionService
            ShellIntrospectionService(desktop, hud, parent=app)

        if settings_place_before_restart is not None:
            desktop.return_to_settings(settings_place_before_restart)
        restart_curtain.lift_once_drawn(desktop)
        wm.start_periodic_refresh(3000)
        start_once_running_stop_on_quit(app, notification_monitor)
        app.aboutToQuit.connect(desktop.leave_for_good)
        app.aboutToQuit.connect(controller.shutdown)
        app.aboutToQuit.connect(wm.close)
        app.aboutToQuit.connect(log_viewer.close)
        return desktop

    def start_session_then_offer_background_hint() -> None:
        desktop = start_session()
        offer_background_hint(FreedesktopNotifier(), desktop)

    def start() -> None:
        run_onboarding_or_start(
            provisioning, provisioning_uc, gamepad, feedback,
            start_session_then_offer_background_hint, first_run_switches(autostart, updates))

    def pass_the_other_gates() -> None:
        _catch_up_with_the_extension(look.worn_theme, display_selection)
        _pass_gates_then([
            lambda: _layer_shell_gate(gamepad_access_view),
            lambda: gamepad_access,
        ], start)

    _pass_gates_then([lambda: _extension_gate(app, gamepad, feedback)], pass_the_other_gates)

    QTimer.singleShot(0, feedback.init)

    exit_code = app.exec()
    session_restart.replace_process_if_requested()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
