import logging
import os
import signal
import sys
from collections.abc import Callable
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
    CEDE_BY_SINKING, Compositor, build_autostart, build_backdrop, build_desktop_surface,
    build_display_placement, build_notification_popups, build_pointer_hiding,
    build_primary_display, build_screensaver_waker,
    build_system_wallpaper, build_tray_icon_source, build_window_manager,
    detect_compositor, layer_shell_available, system_look_family,
)

# The platform and the shell integration must be selected before QApplication is
# created; setdefault lets the environment override (e.g. tests force offscreen).
# Naming an integration Qt cannot load is not a soft failure: the Wayland plugin
# then has none at all and every window stays unmapped, so Kasual runs, logs
# nothing obviously wrong, and is invisible.
COMPOSITOR = detect_compositor()
# Not merely "not GNOME": naming an integration this Qt cannot load leaves the
# Wayland plugin with none at all, and every window then stays unmapped.
LAYER_SHELL = layer_shell_available(COMPOSITOR)
if LAYER_SHELL:
    os.environ.setdefault("QT_WAYLAND_SHELL_INTEGRATION", "layer-shell")

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import QApplication

from version import get_version, test_api_enabled
from session import (
    build_controller, build_tray, defer_start, expire_popups_while_a_gamepad_drives,
    follow_chosen_display, greeted_show, hide_idle_pointer_while_a_gamepad_drives,
    draw_the_controls_in_hand, minimize_if_visible, run_onboarding_or_start, setup_logging,
    wire_notification_badge,
)
from infrastructure.common.audio.feedback import SoundFeedback
from infrastructure.common.single_instance import SingleInstanceGuard
from infrastructure.linux.apps_channel import AppsChannel
from infrastructure.linux.notifications.popups import FreedesktopNotificationPopups
from infrastructure.linux.input.gamepad_watcher import GamepadWatcher
from infrastructure.common.qt.desktop import build_desktop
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
from infrastructure.linux.proc import parent_pid, is_game_pid, process_group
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
from domain.input.steam_input import steam_input_launch_env
from domain.lifecycle.launch_refusal import vod_needs_packaged_firefox
from domain.lifecycle.prompts import LocalizedPrompts
from infrastructure.linux.firefox import firefox_is_a_snap
from infrastructure.linux.notifications.notifications import FreedesktopNotificationMonitor
from infrastructure.linux.notifications.notifier import FreedesktopNotifier
from infrastructure.linux.network.network_manager import NMNetworkControl, NMNetworkMonitor
from domain.notifications.center import NotificationCenter
from infrastructure.common.catalog.preferences import (
    DesktopBackgroundHintMemory, DesktopBorrowedOutputMemory, DesktopHudSetupMemory,
    DesktopAccentPreference, DesktopBackgroundSoundPreference, DesktopInterfaceEffectPreference,
    DesktopFontPreference,
    DesktopLibraryPreference, DesktopOutputPreference,
    DesktopPowerPreference,
    DesktopRoundnessPreference, DesktopThemePreference, DesktopWallpaperPreference,
)
from domain.shell.background_hint import BackgroundHint
from domain.shell.desktop_control import DesktopControl
from infrastructure.common.qt.i18n import install_translations
from infrastructure.linux.session_restart import ExecSessionRestart, replace_this_process
from infrastructure.linux.desktop_remote import DesktopRemote
from domain.display.launched_apps_screen import LaunchedAppsFollowKasual
from domain.display.relaunch import AnnouncedRelaunch
from domain.display.rescale import RescaleWhenIdle
from domain.appearance.accent import AccentPreference, AccentSelection, accent_color
from domain.appearance.interface_effect import InterfaceEffectSelection
from domain.appearance.font import FontSelection
from domain.provisioning.library_arrangement import LibraryArrangement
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
from infrastructure.common.qt.ui.theme import theme_named, with_roundness
from infrastructure.common.qt.ui.typeface import write_with
from infrastructure.common.qt.ui.tv_scaling import kasual_desktop_scale_is_stale, scale_like_a_full_hd_tv
from infrastructure.common.qt.ui.system_theme import system_theme
from infrastructure.linux.appearance_portal import PortalAppearance

logger = logging.getLogger(__name__)

_AUDIO_RETURNS_AFTER_RESUME_WITHIN_S = 15.0


def _extension_gate(app, gamepad, feedback) -> SetupGate | None:
    """On GNOME the helper extension carries every window operation, so nothing
    may start before it answers; everywhere else there is nothing to gate."""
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
    """Without wlr-layer-shell nothing can place its own surfaces, and the
    interface arrives scattered instead of anchored. Non-blocking: Qt binds its
    shell integration at startup, so no card could turn green in this session —
    it says what happened and what to do before the next one.

    X11 and the offscreen platform place windows for their clients, and GNOME's
    helper extension does the same job, so only the rest has anything to miss.
    """
    if LAYER_SHELL or COMPOSITOR is Compositor.GNOME:
        return None
    if QGuiApplication.platformName() != "wayland":
        return None
    from domain.preflight.layer_shell import LayerShellSurfaces
    from domain.preflight.layer_shell_recipes import all_recipes
    from infrastructure.linux.wayland.layer_shell_probe import QtLayerShellProbe

    return SetupGate(
        SetupReadiness(
            LayerShellSurfaces(QtLayerShellProbe()),
            LinuxSystemFacts(),
            all_recipes(),
        ),
        view,
    )


def _hud_gate(view) -> SetupGate | None:
    """Non-blocking, and asked at most once; a machine with no MangoHud config has
    no HUD to lose and is never asked at all."""
    from domain.preflight.hud import HudInSession
    from domain.preflight.hud_recipes import all_recipes
    from infrastructure.linux.hud.mangohud import MangoHudSession

    memory = DesktopHudSetupMemory()
    if not MangoHudControl().is_available() or memory.was_ever_shown():
        return None
    readiness = SetupReadiness(
        HudInSession(MangoHudSession()), LinuxSystemFacts(), all_recipes())
    if readiness.is_ready():
        return None
    memory.mark_shown()
    return SetupGate(readiness, view)


def _wear_the_chosen_theme(preference: ThemePreference, accent: AccentPreference,
                           roundness: RoundnessPreference, appearance: PortalAppearance) -> None:
    chosen = preference.chosen()
    color = accent_color(accent.chosen(), appearance.accent())
    if chosen == SYSTEM:
        theme = system_theme(system_look_family(COMPOSITOR), color)
    else:
        theme = theme_named(chosen, color)
    theme = with_roundness(theme, roundness.chosen().scale)
    styles.use(theme)
    glass.outline_with(theme.rims.plain if theme.rims is not None else None)
    if theme.glass is not None:
        glass.use(build_backdrop(COMPOSITOR, theme.glass))


def _gamepad_access_gate(view) -> SetupGate:
    """Reaching the pad through evdev needs device nodes a desktop session does
    not open by default, and Kasual Desktop cannot tell that apart from having
    no controller at all — so it says so instead of looking broken."""
    rule_source = Path(__file__).parent.parent / "packaging" / RULE_FILE
    return SetupGate(
        SetupReadiness(
            GamepadAccess(LinuxDeviceAccess()),
            LinuxSystemFacts(),
            input_access_recipes(str(rule_source)),
        ),
        view,
    )


def main() -> None:
    # Restore default Ctrl+C handling: Qt's Wayland event loop swallows SIGINT
    # (Python's handler never runs while app.exec() blocks), leaving the app
    # unkillable from the terminal. SIG_DFL lets the OS terminate it directly.
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    log_file = setup_logging(Path.home() / ".local" / "cache" / "kasual")
    version = get_version()
    logger.info("Running Kasual Desktop %s", version)
    logger.info("Detected compositor: %s", COMPOSITOR.value)

    apply_qt_multimedia_overrides()
    app = QApplication(sys.argv)
    app.setApplicationName("Kasual Desktop")
    # Deterministic Wayland app_id: the wm_class the GNOME Helper extension pins by,
    # and the .desktop the compositor associates the window with.
    app.setDesktopFileName("kasual-desktop")
    app.setApplicationVersion(version)
    app.setQuitOnLastWindowClosed(False)
    scale_like_a_full_hd_tv(app, replace_this_process)

    CursorAutoHide(app)

    # Before the single-instance check — its notification is a second instance's
    # only visible string.
    install_root = Path(__file__).parent.parent
    install_translations(app, str(install_root / "locale"))

    guard = SingleInstanceGuard(log_file.parent, FreedesktopNotifier())
    if not guard.try_lock():
        sys.exit(0)
    app.aboutToQuit.connect(guard.release)

    install_bundled_fontawesome5()
    theme_preference = DesktopThemePreference()
    accent_preference = DesktopAccentPreference()
    roundness_preference = DesktopRoundnessPreference()
    appearance = PortalAppearance(parent=app)
    _wear_the_chosen_theme(theme_preference, accent_preference, roundness_preference, appearance)
    font_preference = DesktopFontPreference()
    write_with(app, font_preference.chosen())
    interface_effect = InterfaceEffectSelection(DesktopInterfaceEffectPreference(), effects.wear)

    session_restart = ExecSessionRestart(app)
    relaunch = AnnouncedRelaunch(FreedesktopNotifier(), QtScheduler(), session_restart)
    display_selection = follow_chosen_display(app, build_display_placement(relaunch, COMPOSITOR))

    gamepad = GamepadWatcher()
    keyboard = KeyboardPad(gamepad, app)
    screensaver_waker = build_screensaver_waker(COMPOSITOR)
    gamepad.on_activity(screensaver_waker.poke)
    hide_idle_pointer_while_a_gamepad_drives(app, gamepad, build_pointer_hiding(COMPOSITOR))
    feedback = SoundFeedback()

    autostart = build_autostart(launcher_for(install_root), COMPOSITOR)

    provisioning = DesktopAppProvisioning()
    provisioning_uc = Provisioning(
        provisioning, WhichAppDiscovery(), bundled_base=str(install_root),
    )
    libraries = [SteamLibrary(), HeroicLibrary(), LutrisLibrary()]
    app_adder = AppAdder(XdgInstalledApps(), provisioning_uc, provisioning, libraries=libraries,
                         arrangement=LibraryArrangement(
                             DesktopLibraryPreference(), [library.launcher for library in libraries]))

    gamepad_access_view = QtSetupView(gamepad, feedback)
    gamepad_access = _gamepad_access_gate(gamepad_access_view)

    def keep_launched_apps_on_kasual_screen(process_manager: AppManager) -> None:
        primary = build_primary_display(COMPOSITOR)
        if primary is None:
            return
        primary.reclaim()
        launched_apps = LaunchedAppsFollowKasual(process_manager, primary, QtScheduler())
        app.aboutToQuit.connect(launched_apps.release)

    def rescale_when_idle(process_manager: AppManager) -> None:
        rescale = RescaleWhenIdle(lambda: kasual_desktop_scale_is_stale(app), process_manager, relaunch)
        ScreenWatcher(rescale.rescale_if_needed, parent=app)

    def sound_follows_kasual(audio_outputs: PactlAudioOutputs,
                             worker: AudioWorker) -> BackgroundKasualOutput:
        kasual_output = BackgroundKasualOutput(
            KasualOutput(DesktopOutputPreference(), audio_outputs,
                         DesktopBorrowedOutputMemory(),
                         PollingPatience(within_s=_AUDIO_RETURNS_AFTER_RESUME_WITHIN_S)),
            worker,
        )
        if not gamepad.is_connected():
            kasual_output.give_back()
        app.aboutToQuit.connect(kasual_output.give_back_before_exit)
        return kasual_output

    def start_session() -> DesktopControl:
        """Bring up the Desktop and controller from the (now-provisioned) apps.

        Deferred behind onboarding via a callback continuation rather than a
        nested QEventLoop, matching how the rest of the app defers work."""
        apps = load_apps()
        logger.info("Loaded %d apps", len(apps))

        wm = build_window_manager(COMPOSITOR)
        # One PowerControl shared by the Desktop's action runner and the Application.
        power = SilencedPowerControl(SystemdPowerControl(), feedback, QtScheduler())

        # One persisted power-default preference is the single source of truth
        # shared by the Home Overlay's Power split-button and the top bar's
        # single Power button.
        power_preference = DesktopPowerPreference()

        # Recent-notifications feature: the freedesktop monitor (source port) feeds
        # the platform-agnostic NotificationCenter, which the Desktop's overlay reads.
        notification_center = NotificationCenter()
        # Parented to the QApplication so Qt owns it for the app's lifetime: as a
        # local it would otherwise be garbage-collected after start_session()
        # returns — before the deferred QTimer.singleShot(0, …start) below fires —
        # and the monitor would silently never start.
        notification_monitor = FreedesktopNotificationMonitor(parent=app)
        notification_monitor.on_notification(notification_center.record)

        notification_popups = build_notification_popups(COMPOSITOR)
        expire_popups_while_a_gamepad_drives(gamepad, notification_popups)
        if isinstance(notification_popups, FreedesktopNotificationPopups):
            defer_start(app, notification_popups)

        volume = PactlVolumeControl()
        audio_worker = AudioWorker()
        audio_outputs = PactlAudioOutputs()
        kasual_output = sound_follows_kasual(audio_outputs, audio_worker)
        brightness = select_brightness_control()
        # Ahead of the controller below: launching a game already needs it.
        hud = MangoHudControl()
        process_manager = AppManager()
        keep_launched_apps_on_kasual_screen(process_manager)
        rescale_when_idle(process_manager)
        def ask_to_restart(question: str, agreed: Callable[[], None]) -> None:
            desktop.show_confirm(question, agreed)

        accent_selection = AccentSelection(
            accent_preference, TILE_COLORS, session_restart, ask=ask_to_restart)
        appearance.on_change(accent_selection.system_accent_changed)
        wallpaper = WallpaperSelection(
            DesktopWallpaperPreference(), build_system_wallpaper(COMPOSITOR), os.path.isfile,
            picture_pixels)
        background_sound = BackgroundSoundSelection(
            DesktopBackgroundSoundPreference(), lambda file: str(asset_dir("sounds") / "bg" / file),
            os.path.isfile)
        appearance_settings = AppearanceSettings(
            session_restart, ask_to_restart,
            theme=ThemeSelection(theme_preference), font=FontSelection(font_preference),
            accent=accent_selection,
            roundness=RoundnessSelection(roundness_preference), wallpaper=wallpaper,
            interface_effect=interface_effect)
        desktop = build_desktop(
            apps=apps, gamepad=gamepad, window_manager=wm,
            wallpaper=wallpaper, feedback=feedback,
            volume=volume, brightness=brightness,
            power=power, scheduler=QtScheduler(),
            process_manager=process_manager, notifications=notification_center,
            notification_popups=notification_popups,
            network_control=NMNetworkControl(),
            displays=display_selection,
            audio_outputs=audio_outputs,
            audio_output=kasual_output,
            autostart=autostart,
            appearance_settings=appearance_settings,
            background_sound=background_sound,
            order_store=DesktopTileOrderStore(),
            settings_store=DesktopTileSettingsStore(),
            app_pinning=DesktopAppPinning(),
            surface=build_desktop_surface(COMPOSITOR),
            parent_of=parent_pid,
            group_of=process_group,
            is_game_pid=is_game_pid,
            app_adder=app_adder,
            setup_gate=gamepad_access,
            setup_view=gamepad_access_view,
            power_preference=power_preference,
            launch_env=lambda app: {**hud_launch_env(hud, app), **steam_input_launch_env(app)},
            launch_refusal=vod_needs_packaged_firefox(firefox_is_a_snap, LocalizedPrompts()),
            deferred_hide_factory=lambda wm_, pm_, on_cede, on_hide:
                DeferredHide(wm_, pm_, on_cede=on_cede, on_hide=on_hide,
                             always_cede=COMPOSITOR in CEDE_BY_SINKING),
            deferred_show_factory=lambda wm_, pm_, on_show:
                DeferredShow(wm_, pm_, on_show=on_show),
            cede_depth_factory=lambda wm_, pm_, on_sink:
                CedeDepthWatcher(wm_, pm_, on_sink=on_sink),
        )
        wallpaper.on_change(desktop.wear_wallpaper)
        background_sound.on_change(desktop.hear_background_sound)
        keyboard.let_escape_mean(desktop.escape_meaning)
        # Subscribed after `record` above, so the count is already updated when
        # this runs; delivered on the GUI thread by the monitor's signal hop.
        wire_notification_badge(notification_monitor, desktop)

        if COMPOSITOR is Compositor.KDE:
            from infrastructure.kde.display.follow_kasual import KdeWindowsFollowKasual
            follow_kasual = KdeWindowsFollowKasual(paused=desktop.is_paused)
            follow_kasual.setParent(app)
            follow_kasual.start()
            app.aboutToQuit.connect(follow_kasual.stop)
        elif COMPOSITOR is Compositor.COSMIC:
            from infrastructure.cosmic.wm.window_manager import CosmicWindowManager
            if isinstance(wm, CosmicWindowManager):
                wm.follow_kasual(paused=desktop.is_paused)

        # No screensaver while the Desktop is on screen; released when it hides,
        # so an idle session with KD minimized still locks/blanks normally.
        inhibitor = ScreenSaverInhibitor()
        VisibilityInhibitor(inhibitor, parent=app).watch(desktop)
        app.aboutToQuit.connect(inhibitor.release)

        # Parented to `app`, or this QObject would be GC'd once this method
        # returns, silently tearing down its D-Bus subscriptions.
        network_monitor = NMNetworkMonitor(parent=app)
        network_monitor.on_changed(desktop.update_network_status)
        desktop.update_network_status(network_monitor.current())

        # The log viewer runs in its own process so it is a normal xdg window,
        # not a layer-shell surface (see LogViewerLauncher).
        log_viewer = LogViewerLauncher(
            log_file=str(log_file),
            entry=Path(__file__).parent / "log_viewer_main.py",
        )
        tray = build_tray(
            feedback=feedback, desktop=desktop, log_viewer=log_viewer,
            version=version, gamepad=gamepad, displays=display_selection,
            quit_fn=app.quit, icon_for=build_tray_icon_source(),
        )

        DesktopRemote(show=greeted_show(feedback, desktop),
                      hide=minimize_if_visible(desktop), parent=app)

        controller = build_controller(
            gamepad=gamepad, desktop=desktop, tray=tray, wm=wm,
            power=power, hud=hud, sound=kasual_output,
        )

        draw_the_controls_in_hand(gamepad, keyboard, desktop, pad_connected=gamepad.is_connected())
        apps_channel = AppsChannel(
            gamepad.on_app_frame, gamepad.on_connected, gamepad.on_pad_holder_changed,
            desktop.app_control.foreground_pid, process_manager.all_running_pids, parent_pid,
            parent=app, on_hints_changed=desktop.refresh_app_hints,
        )
        desktop.follow_app_hints(apps_channel.hints_in_front)

        if test_api_enabled():
            from infrastructure.linux.introspection import ShellIntrospectionService
            # Parented to `app` for the same reason as the monitors above.
            ShellIntrospectionService(desktop, hud, parent=app)

        wm.start_periodic_refresh(3000)
        # Start the notification monitor only once the event loop is running, so
        # its subprocess spawn can never sit on the critical startup path (e.g.
        # delaying the gamepad-connected activation). Non-essential to bring-up.
        defer_start(app, notification_monitor)
        app.aboutToQuit.connect(controller.shutdown)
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

    def check_hud() -> None:
        hud_setup = _hud_gate(gamepad_access_view)
        if hud_setup is None:
            start()
        else:
            hud_setup.ensure(start)

    def check_gamepad_access() -> None:
        gamepad_access.ensure(check_hud)

    def check_layer_shell() -> None:
        layer_shell = _layer_shell_gate(gamepad_access_view)
        if layer_shell is None:
            check_gamepad_access()
        else:
            layer_shell.ensure(check_gamepad_access)

    extension = _extension_gate(app, gamepad, feedback)
    if extension is None:
        check_layer_shell()
    else:
        extension.ensure(check_layer_shell)

    QTimer.singleShot(0, feedback.init)

    exit_code = app.exec()
    session_restart.replace_process_if_requested()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
