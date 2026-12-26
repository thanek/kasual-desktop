import logging
import os
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))

if sys.argv[1:] == ["--version"]:
    from version import get_version
    print(f"Kasual Desktop {get_version()}")
    sys.exit(0)

from infrastructure.linux.desktop_remote import is_remote_command, tell_running_desktop
if is_remote_command(sys.argv[1:]):
    sys.exit(tell_running_desktop(sys.argv[1]))

from infrastructure.linux.compositor import (
    Compositor, build_autostart, build_backdrop, build_desktop_surface,
    build_display_placement, build_notification_popups, build_pointer_hiding,
    build_primary_display, build_screensaver_waker,
    build_system_wallpaper, build_tray_icon_source, build_window_manager,
    detect_compositor, layer_shell_available, let_launched_windows_follow_kasual,
    system_look_family,
)

COMPOSITOR = detect_compositor()
# Before QApplication; naming an integration Qt cannot load leaves every window unmapped.
LAYER_SHELL = layer_shell_available(COMPOSITOR)
if LAYER_SHELL:
    os.environ.setdefault("QT_WAYLAND_SHELL_INTEGRATION", "layer-shell")

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QGuiApplication, QPixmap
from PyQt6.QtWidgets import QApplication

from version import get_version, test_api_enabled
from session import (
    build_controller, build_tray, draw_the_controls_in_hand, expire_popups_while_a_gamepad_drives,
    follow_chosen_display, greeted_show, hide_idle_pointer_while_a_gamepad_drives,
    minimize_if_visible, run_onboarding_or_start, setup_logging,
    start_once_running_stop_on_quit, wire_notification_badge,
)
from infrastructure.common.audio.feedback import SoundFeedback
from infrastructure.common.single_instance import SingleInstanceGuard
from infrastructure.linux.apps_channel import AppsChannel
from infrastructure.linux.input.gamepad_watcher import GamepadWatcher
from infrastructure.common.qt.desktop import (
    Desktop, GamepadAccessCheck, LaunchPolicy, ProcessFacts, TileStores, TransitionFactories, build_desktop,
)
from infrastructure.linux.qt.desktop.cede_depth import CedeDepthWatcher
from infrastructure.linux.qt.desktop.deferred_hide import DeferredHide
from infrastructure.linux.qt.desktop.deferred_show import DeferredShow
from infrastructure.common.qt.cursor_auto_hide import CursorAutoHide
from infrastructure.common.qt.ui.keyboard_pad import KeyboardPad
from infrastructure.common.qt.icons import install_bundled_fontawesome5
from infrastructure.common.catalog.app_config import (
    DesktopAppProvisioning, DesktopTileSettingsStore, DesktopTileOrderStore,
    load_apps,
)
from infrastructure.linux.autostart import launcher_for
from infrastructure.linux.catalog.app_discovery import WhichAppDiscovery
from infrastructure.linux.catalog.app_pinning import DesktopAppPinning
from infrastructure.linux.catalog.installed_apps import XdgInstalledApps
from infrastructure.linux.catalog.heroic_library import HeroicLibrary
from infrastructure.linux.catalog.lutris_library import LutrisLibrary
from infrastructure.linux.catalog.steam_library import SteamLibrary
from domain.provisioning.provisioning import Provisioning
from domain.provisioning.add_apps import AppAdder
from domain.input_access.recipes import all_recipes as input_access_recipes
from domain.input_access.requirement import GamepadAccess
from domain.setup.gate import SetupGate
from domain.setup.readiness import SetupReadiness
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
from infrastructure.linux.audio.background import AudioWorker, BackgroundKasualOutput
from domain.audio.kasual_output import KasualOutput
from infrastructure.common.audio.patience import PollingPatience
from infrastructure.linux.audio.volume import PactlVolumeControl
from infrastructure.linux.display.brightness import select_brightness_control
from infrastructure.linux.display.screensaver import (
    ScreenSaverInhibitor, VisibilityInhibitor,
)
from infrastructure.common.qt.scheduler import QtScheduler
from infrastructure.linux.hud.mangohud import MangoHudControl
from domain.system.hud import hud_launch_env
from domain.catalog.web_kiosk import kiosk_launch_env
from domain.input.steam_input import steam_input_launch_env
from domain.lifecycle.launch_refusal import web_kiosk_needs_a_firefox_for_the_pad
from domain.lifecycle.prompts import LocalizedPrompts
from infrastructure.linux.firefox import firefox_cannot_load_the_pad_extension
from infrastructure.linux.notifications.notifications import FreedesktopNotificationMonitor
from infrastructure.linux.notifications.notifier import FreedesktopNotifier
from infrastructure.linux.network.network_manager import NMNetworkControl, NMNetworkMonitor
from domain.notifications.center import NotificationCenter
from domain.notifications.popups import NotificationPopups
from infrastructure.common.catalog.preferences import (
    DesktopBackgroundHintMemory, DesktopBorrowedOutputMemory,
    DesktopAccentPreference, DesktopBackgroundSoundPreference, DesktopClockPreference,
    DesktopInterfaceEffectPreference,
    DesktopInterfaceSizePreference,
    DesktopFontPreference,
    DesktopLibraryPreference, DesktopOutputPreference,
    DesktopPowerPreference,
    DesktopRoundnessPreference, DesktopThemePreference, DesktopWallpaperPreference,
)
from domain.shell.background_hint import BackgroundHint
from domain.shell.desktop_control import DesktopControl
from infrastructure.common.qt.i18n import install_translations
from infrastructure.common.lifecycle.settings_bookmark import EnvironmentSettingsBookmark
from infrastructure.common.qt.ui.target_screen import target_screen
from infrastructure.linux.quit_signals import QuitOnSignals
from infrastructure.linux.restart_curtain import RestartCurtain, StillFrame
from infrastructure.linux.session_restart import ExecSessionRestart, replace_this_process
from infrastructure.linux.desktop_remote import DesktopRemote
from domain.display.launched_apps_screen import LaunchedAppsFollowKasual
from domain.display.relaunch import AnnouncedRelaunch
from domain.display.rescale import RescaleWhenIdle
from domain.display.selection import DisplaySelection
from domain.appearance.accent import AccentPreference, AccentSelection, accent_color
from domain.appearance.interface_effect import InterfaceEffectSelection
from domain.appearance.interface_size import InterfaceSizeSelection
from domain.appearance.font import FontSelection
from domain.provisioning.library_arrangement import LibraryArrangement
from domain.system.clock_display import ClockDisplay
from domain.appearance.roundness import RoundnessPreference, RoundnessSelection
from domain.appearance.theme import SYSTEM, ThemePreference, ThemeSelection
from domain.appearance.settings import AppearanceSettings
from domain.appearance.wallpaper import WallpaperSelection
from domain.audio.background_sound import BackgroundSoundSelection
from infrastructure.common.bundled import asset_dir
from domain.menu.palette import TILE_COLORS
from infrastructure.common.qt.ui import effects, glass, styles
from infrastructure.common.qt.ui.picture_pixels import picture_pixels
from infrastructure.common.qt.ui.screen_watcher import ScreenWatcher
from infrastructure.common.qt.ui.theme import Theme, theme_named, with_roundness
from infrastructure.common.qt.ui.typeface import Typeface
from infrastructure.common.qt.ui.tv_scaling import (
    kasual_desktop_scale_is_stale, scale_to_the_screens, scaled_by_the_user,
)
from infrastructure.common.qt.ui.system_theme import system_theme
from infrastructure.common.qt.ui.wallpaper_snapshot import runtime_folder, save_wallpaper_snapshot
from infrastructure.linux.appearance_portal import PortalAppearance

logger = logging.getLogger(__name__)

_AUDIO_RETURNS_AFTER_RESUME_WITHIN_S = 15.0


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
            LayerShellSurfaces(lambda: layer_shell_available(COMPOSITOR)),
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


def _wear_the_chosen_theme(preference: ThemePreference, accent: AccentPreference,
                           roundness: RoundnessPreference, appearance: PortalAppearance) -> Theme:
    chosen = preference.chosen()
    color = accent_color(accent.chosen(), appearance.accent())
    if chosen == SYSTEM:
        theme = system_theme(system_look_family(COMPOSITOR), color)
    else:
        theme = theme_named(chosen, color)
    theme = with_roundness(theme, roundness.chosen().scale)
    styles.use(theme)
    glass.outline_with(theme.rims.plain if theme.rims is not None else None)
    _frost_what_lies_behind(theme)
    return theme


def _frost_what_lies_behind(theme: Theme) -> None:
    if theme.glass is not None:
        glass.use(build_backdrop(COMPOSITOR, theme.glass))


def _catch_up_with_the_extension(theme: Theme, displays: DisplaySelection) -> None:
    if COMPOSITOR is Compositor.GNOME:
        _frost_what_lies_behind(theme)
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


@dataclass(frozen=True)
class _ChosenLook:
    theme: DesktopThemePreference
    worn_theme: Theme
    accent: DesktopAccentPreference
    roundness: DesktopRoundnessPreference
    font: FontSelection
    portal: PortalAppearance
    interface_effect: InterfaceEffectSelection


def _create_application(version: str, install_root: Path,
                        interface_size: InterfaceSizeSelection) -> QApplication:
    apply_qt_multimedia_overrides()
    app = QApplication(sys.argv)
    app.setApplicationName("Kasual Desktop")
    # The app_id the GNOME helper extension pins by, and the .desktop the compositor associates.
    app.setDesktopFileName("kasual-desktop")
    app.setApplicationVersion(version)
    app.setQuitOnLastWindowClosed(False)
    scale_to_the_screens(app, interface_size.worn_tile_share, replace_this_process)
    CursorAutoHide(app)
    install_translations(app, str(install_root / "locale"))
    return app


def _quit_if_already_running(app: QApplication, log_file: Path) -> SingleInstanceGuard:
    guard = SingleInstanceGuard(log_file.parent, FreedesktopNotifier())
    if not guard.try_lock():
        sys.exit(0)
    app.aboutToQuit.connect(guard.release)
    return guard


def _wear_the_chosen_look(app: QApplication) -> _ChosenLook:
    install_bundled_fontawesome5()
    theme = DesktopThemePreference()
    accent = DesktopAccentPreference()
    roundness = DesktopRoundnessPreference()
    font = FontSelection(DesktopFontPreference(), Typeface(app).wear)
    portal = PortalAppearance(parent=app)
    return _ChosenLook(
        theme=theme,
        worn_theme=_wear_the_chosen_theme(theme, accent, roundness, portal),
        accent=accent,
        roundness=roundness,
        font=font,
        portal=portal,
        interface_effect=InterfaceEffectSelection(DesktopInterfaceEffectPreference(), effects.wear),
    )


def _app_adder(provisioning: DesktopAppProvisioning, provisioning_uc: Provisioning) -> AppAdder:
    libraries = [SteamLibrary(), HeroicLibrary(), LutrisLibrary()]
    arrangement = LibraryArrangement(
        DesktopLibraryPreference(), [library.launcher for library in libraries])
    return AppAdder(XdgInstalledApps(), provisioning_uc, provisioning, libraries=libraries,
                    arrangement=arrangement)


def _keep_launched_apps_on_kasual_screen(app: QApplication, process_manager: AppManager) -> None:
    primary = build_primary_display(COMPOSITOR)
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


def _sound_follows_kasual(app: QApplication, gamepad: GamepadWatcher,
                          audio_outputs: PactlAudioOutputs) -> BackgroundKasualOutput:
    kasual_output = BackgroundKasualOutput(
        KasualOutput(DesktopOutputPreference(), audio_outputs,
                     DesktopBorrowedOutputMemory(),
                     PollingPatience(within_s=_AUDIO_RETURNS_AFTER_RESUME_WITHIN_S)),
        AudioWorker(),
    )
    if not gamepad.is_connected():
        kasual_output.give_back()
    app.aboutToQuit.connect(kasual_output.give_back_before_exit)
    return kasual_output


def _notification_popups(app: QApplication, gamepad: GamepadWatcher) -> NotificationPopups:
    popups = build_notification_popups(COMPOSITOR)
    expire_popups_while_a_gamepad_drives(gamepad, popups)
    start_once_running_stop_on_quit(app, popups)
    return popups


def _appearance_settings(look: _ChosenLook, interface_size: InterfaceSizeSelection,
                         session_restart: ExecSessionRestart,
                         ask_to_restart: Callable[[str, Callable[[], None]], None],
                         settings_bookmark: EnvironmentSettingsBookmark,
                         ) -> AppearanceSettings:
    accent = AccentSelection(look.accent, TILE_COLORS, session_restart, ask=ask_to_restart)
    look.portal.on_change(accent.system_accent_changed)
    wallpaper = WallpaperSelection(
        DesktopWallpaperPreference(), build_system_wallpaper(COMPOSITOR), os.path.isfile,
        picture_pixels)
    return AppearanceSettings(
        session_restart, settings_bookmark,
        theme=ThemeSelection(look.theme), font=look.font,
        accent=accent, roundness=RoundnessSelection(look.roundness), wallpaper=wallpaper,
        interface_effect=look.interface_effect,
        interface_size=None if scaled_by_the_user() else interface_size)


def _background_sound() -> BackgroundSoundSelection:
    return BackgroundSoundSelection(
        DesktopBackgroundSoundPreference(), lambda file: str(asset_dir("sounds") / "bg" / file),
        os.path.isfile)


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
            **kiosk_launch_env(app.kiosk_window_class, save_wallpaper),
        },
        refusal=web_kiosk_needs_a_firefox_for_the_pad(
            firefox_cannot_load_the_pad_extension, LocalizedPrompts()),
    )


def _no_screensaver_while_shown(app: QApplication, desktop: Desktop) -> None:
    inhibitor = ScreenSaverInhibitor()
    VisibilityInhibitor(inhibitor, parent=app).watch(desktop)
    app.aboutToQuit.connect(inhibitor.release)


def _show_network_status(app: QApplication, desktop: Desktop) -> None:
    network_monitor = NMNetworkMonitor(parent=app)
    network_monitor.on_changed(desktop.update_network_status)
    desktop.update_network_status(network_monitor.current())


def _still_frame(desktop: Desktop) -> StillFrame | None:
    if not desktop.is_visible():
        return None
    screen = target_screen()
    return StillFrame(desktop.wallpaper_in_sight(), screen.name() if screen is not None else "")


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


def main() -> None:
    log_file = setup_logging(Path.home() / ".local" / "cache" / "kasual")
    version = get_version()
    logger.info("Running Kasual Desktop %s", version)
    logger.info("Detected compositor: %s", COMPOSITOR.value)

    install_root = Path(__file__).parent.parent
    interface_size = InterfaceSizeSelection(DesktopInterfaceSizePreference())
    app = _create_application(version, install_root, interface_size)
    QuitOnSignals(app)
    single_instance_lock_held_while_running = _quit_if_already_running(app, log_file)  # noqa: F841
    look = _wear_the_chosen_look(app)

    restart_curtain = RestartCurtain(Path(__file__).parent / "restart_curtain_main.py")
    session_restart = ExecSessionRestart(app, restart_curtain.draw)
    settings_bookmark = EnvironmentSettingsBookmark()
    settings_place_before_restart = settings_bookmark.take()
    relaunch = AnnouncedRelaunch(FreedesktopNotifier(), QtScheduler(), session_restart)
    display_selection = follow_chosen_display(app, build_display_placement(relaunch, COMPOSITOR))

    gamepad = GamepadWatcher()
    keyboard = KeyboardPad(gamepad, app)
    gamepad.on_activity(build_screensaver_waker(COMPOSITOR).poke)
    hide_idle_pointer_while_a_gamepad_drives(app, gamepad, build_pointer_hiding(COMPOSITOR))
    feedback = SoundFeedback()

    autostart = build_autostart(launcher_for(install_root), COMPOSITOR)
    provisioning = DesktopAppProvisioning()
    provisioning_uc = Provisioning(
        provisioning, WhichAppDiscovery(), bundled_base=str(install_root),
    )
    app_adder = _app_adder(provisioning, provisioning_uc)
    gamepad_access_view = QtSetupView(gamepad, feedback)
    gamepad_access = _gamepad_access_gate(gamepad_access_view)

    def start_session() -> DesktopControl:
        apps = load_apps()
        logger.info("Loaded %d apps", len(apps))

        wm = build_window_manager(COMPOSITOR)
        power = SilencedPowerControl(SystemdPowerControl(), feedback, QtScheduler())
        notification_center = NotificationCenter()
        # Parented to app: as a local it would be collected before its deferred start.
        notification_monitor = FreedesktopNotificationMonitor(parent=app)
        notification_monitor.on_notification(notification_center.record)

        audio_outputs = PactlAudioOutputs()
        kasual_output = _sound_follows_kasual(app, gamepad, audio_outputs)
        hud = MangoHudControl()
        process_manager = AppManager()
        _keep_launched_apps_on_kasual_screen(app, process_manager)
        _rescale_when_idle(app, interface_size, process_manager, relaunch)

        def ask_to_restart(question: str, agreed: Callable[[], None]) -> None:
            desktop.show_confirm(question, agreed)

        appearance_settings = _appearance_settings(
            look, interface_size, session_restart, ask_to_restart, settings_bookmark)
        wallpaper = appearance_settings.wallpaper
        background_sound = _background_sound()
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
            appearance_settings=appearance_settings,
            background_sound=background_sound,
            tile_stores=TileStores(order=DesktopTileOrderStore(),
                                   settings=DesktopTileSettingsStore(),
                                   pinning=DesktopAppPinning()),
            surface=build_desktop_surface(COMPOSITOR),
            process_facts=ProcessFacts(parent_of=parent_pid, group_of=process_group,
                                       runs=is_process_running,
                                       is_game_pid=is_game_pid),
            app_adder=app_adder,
            gamepad_access=GamepadAccessCheck(gamepad_access, gamepad_access_view),
            power_preference=DesktopPowerPreference(),
            launch_policy=_launch_policy(hud, lambda: desktop.wallpaper_in_sight()),
            hud_setup=_hud_setup(hud),
            clock=ClockDisplay(DesktopClockPreference()),
            transition_factories=_transition_factories(),
        )
        restart_curtain.draw_from(lambda: _still_frame(desktop))
        wallpaper.on_change(desktop.wear_wallpaper)
        background_sound.on_change(desktop.hear_background_sound)
        keyboard.let_escape_mean(desktop.escape_meaning)
        wire_notification_badge(notification_monitor, desktop)
        let_launched_windows_follow_kasual(COMPOSITOR, wm, desktop.is_paused, app)
        _no_screensaver_while_shown(app, desktop)
        _show_network_status(app, desktop)

        log_viewer = LogViewerLauncher(
            log_file=str(log_file),
            entry=Path(__file__).parent / "log_viewer_main.py",
        )
        tray = build_tray(
            feedback=feedback, desktop=desktop, log_viewer=log_viewer,
            version=version, gamepad=gamepad, displays=display_selection,
            quit_fn=app.quit, icon_for=build_tray_icon_source(),
        )
        controller = build_controller(
            gamepad=gamepad, desktop=desktop, tray=tray, wm=wm,
            power=power, hud=hud, sound=kasual_output,
        )
        DesktopRemote(show=greeted_show(feedback, desktop),
                      hide=minimize_if_visible(desktop),
                      show_menu=controller.show_menu, hide_menu=controller.hide_menu,
                      toggle_menu=controller.toggle_menu, parent=app)

        draw_the_controls_in_hand(gamepad, keyboard, desktop, pad_connected=gamepad.is_connected())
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
        BackgroundHint(
            notifier=FreedesktopNotifier(),
            memory=DesktopBackgroundHintMemory(),
            desktop=desktop,
            scheduler=QtScheduler(),
        ).offer()

    def start() -> None:
        run_onboarding_or_start(
            provisioning, provisioning_uc, gamepad, feedback,
            start_session_then_offer_background_hint, autostart)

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
