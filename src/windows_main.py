#!/usr/bin/env python3
"""Windows entry point for Kasual Desktop, wiring the shared Desktop onto Windows adapters."""

import logging
import os
import sys
from pathlib import Path
from tempfile import gettempdir

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))

if sys.argv[1:] == ["--version"]:
    from version import get_version
    print(f"Kasual Desktop {get_version()}")
    sys.exit(0)

from infrastructure.common.remote_commands import is_remote_command
if is_remote_command(sys.argv[1:]):
    from infrastructure.windows.desktop_remote import tell_running_desktop
    sys.exit(tell_running_desktop(sys.argv[1]))

logger = logging.getLogger(__name__)


def main():
    from infrastructure.windows.app_identity import introduce_ourselves_to_windows
    introduce_ourselves_to_windows()

    from PyQt6.QtWidgets import QApplication

    from session import (
        build_controller, build_tray, draw_the_controls_in_hand, draw_the_menu_shortcut,
        first_run_switches, follow_chosen_display,
        greeted_show, hide_idle_pointer_while_a_gamepad_drives, minimize_if_visible,
        no_screensaver_while_shown, offer_background_hint, quit_once_answered,
        run_onboarding_or_start, setup_logging, sound_follows_kasual,
        start_once_running_stop_on_quit, still_frame_of, tell_about_new_versions, update_watch,
        wire_notification_badge,
    )

    log_dir = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "kasual-desktop"
    log_file = setup_logging(log_dir)

    from infrastructure.windows.display.scaling import set_the_scale_of_windows_aside
    set_the_scale_of_windows_aside()
    app = QApplication(sys.argv)
    app.setApplicationName("Kasual Desktop")
    app.setQuitOnLastWindowClosed(False)

    from domain.appearance.interface_size import InterfaceSizeSelection
    from infrastructure.common.catalog.preferences import DesktopInterfaceSizePreference
    from infrastructure.common.qt.ui.tv_scaling import (
        kasual_desktop_scale_is_stale, scale_to_the_screens,
    )
    from infrastructure.windows.session_restart import (
        SuccessorSessionRestart, hand_over_to_a_successor,
    )
    interface_size = InterfaceSizeSelection(DesktopInterfaceSizePreference())
    scale_to_the_screens(app, interface_size.worn_tile_share, hand_over_to_a_successor)

    from infrastructure.common.single_instance import SingleInstanceGuard
    from infrastructure.windows.desktop_remote import show_running_desktop
    guard = SingleInstanceGuard(log_file.parent, show_running_desktop)
    if not guard.try_lock():
        sys.exit(0)
    app.aboutToQuit.connect(guard.release)

    from infrastructure.common.qt.i18n import install_translations
    install_translations(app, str(Path(__file__).parent.parent / "locale"))

    from infrastructure.common.lifecycle.settings_bookmark import EnvironmentSettingsBookmark
    from infrastructure.common.qt.ui.glass import NoBackdrop
    from infrastructure.common.qt.ui.system_theme import Family
    from infrastructure.windows.display.accent import WindowsAccent
    from infrastructure.windows.restart_curtain import RestartCurtain
    from look import appearance_settings, background_sound, wear_the_chosen_look
    look = wear_the_chosen_look(
        app, Family.FLUENT, WindowsAccent(parent=app), backdrop_for=lambda _glass: NoBackdrop())
    restart_curtain = RestartCurtain(Path(__file__).parent / "windows_curtain_main.py")
    session_restart = SuccessorSessionRestart(app, restart_curtain.draw)
    settings_bookmark = EnvironmentSettingsBookmark()
    settings_place_before_restart = settings_bookmark.take()

    from version import get_version, test_api_enabled
    version = get_version()

    from infrastructure.common.qt.ui import top_surface
    from infrastructure.common.qt.desktop.cede_depth import CedeDepthWatcher
    from infrastructure.common.qt.desktop.deferred_show import DeferredShow
    from infrastructure.windows.qt.desktop_surface import WindowsDesktopSurface, WindowsLaunchHide
    from infrastructure.windows.qt.foreground_keeper import ForegroundKeeper
    from infrastructure.windows.qt.overlay_surfaces import TopmostOverlays
    from infrastructure.windows.wm.foreground import follow_other_windows
    foreground_keeper = ForegroundKeeper()
    follow_other_windows(foreground_keeper.other_window_in_front)
    surface = WindowsDesktopSurface(foreground_keeper)
    top_surface.use(TopmostOverlays(foreground_keeper, desktop=lambda: surface.widget))

    from infrastructure.common.qt.ui.screen_placement import RepositioningPlacement
    from infrastructure.common.qt.ui.keyboard_pad import KeyboardPad
    display_selection = follow_chosen_display(app, RepositioningPlacement())

    from infrastructure.windows.input.gamepad_watcher import WindowsGamepadWatcher
    from infrastructure.windows.wm.window_manager import WindowsWindowManager
    from infrastructure.windows.display.wallpaper import WindowsSystemWallpaper
    from infrastructure.windows.catalog.app_manager import WindowsAppManager

    from domain.input.recall_shortcut import RecallShortcut
    from infrastructure.common.catalog.preferences import DesktopRecallShortcutPreference

    recall_shortcut = RecallShortcut(DesktopRecallShortcutPreference())
    gamepad = WindowsGamepadWatcher(recall_shortcut)
    gamepad.on_pad_holder_changed(foreground_keeper.pad_holder_changed)
    foreground_keeper.watch_guide(gamepad)
    keyboard = KeyboardPad(gamepad, app)

    from infrastructure.common.qt.cursor_auto_hide import CursorAutoHide
    from infrastructure.windows.input.pointer_hiding import WindowsPointerHiding
    CursorAutoHide(app)
    hide_idle_pointer_while_a_gamepad_drives(app, gamepad, WindowsPointerHiding(app))

    from infrastructure.common.display.screensaver import ScreenSaverWaker
    from infrastructure.windows.display.screensaver import (
        WindowsScreenSaverInhibitor, restart_the_idle_countdown,
    )
    gamepad.on_activity(ScreenSaverWaker(restart_the_idle_countdown).poke)

    wm = WindowsWindowManager()
    process_manager = WindowsAppManager()

    from infrastructure.common.audio.feedback import SoundFeedback
    feedback = SoundFeedback()
    # Not deferred: a pad connected at launch plays the START cue before a deferred init would run.
    feedback.init()

    from infrastructure.windows.power.power import WindowsPowerControl
    from infrastructure.windows.audio.outputs import WindowsAudioOutputs
    from infrastructure.windows.audio.volume import WindowsVolumeControl
    from infrastructure.windows.display.brightness import WindowsBrightnessControl
    from infrastructure.windows.network.network import WindowsNetworkProbe, WindowsNetworkControl
    from infrastructure.windows.catalog.app_pinning import WindowsAppPinning
    from infrastructure.windows.hud.rtss import WindowsRtssHudControl
    from infrastructure.windows.hud.rtss_shmem import RtssAppProbe
    from infrastructure.windows.proc import is_program_running, parent_pid
    from infrastructure.common.qt.scheduler import QtScheduler
    from domain.notifications.center import NotificationCenter

    power = WindowsPowerControl()
    volume = WindowsVolumeControl()
    brightness = WindowsBrightnessControl()
    from infrastructure.common.catalog.preferences import (
        DesktopClockPreference, DesktopLibraryPreference, DesktopLibraryShortcutPreference,
        DesktopPowerPreference,
    )
    power_preference = DesktopPowerPreference()
    from domain.system.clock_display import ClockDisplay

    from domain.provisioning.provisioning import Provisioning as ProvisioningUseCase
    from domain.provisioning.add_apps import AppAdder
    from infrastructure.common.catalog.app_config import (
        load_apps, DesktopAppProvisioning,
        DesktopTileOrderStore, DesktopTileSettingsStore,
    )
    from infrastructure.windows.catalog.app_discovery import WindowsAppDiscovery
    from infrastructure.windows.catalog.installed_apps import StartMenuApps

    from infrastructure.windows.autostart import WindowsAutostart, command_running
    autostart = WindowsAutostart(command_running(Path(__file__).resolve()))

    updates = update_watch(version)
    provisioning = DesktopAppProvisioning()
    provisioning_uc = ProvisioningUseCase(
        provisioning,
        WindowsAppDiscovery(),
        bundled_base=str(Path(__file__).parent.parent),
    )
    from infrastructure.windows.catalog.epic_library import EpicLibrary
    from infrastructure.windows.catalog.game_libraries import heroic_library, steam_library
    from domain.provisioning.library_arrangement import LibraryArrangement
    from domain.provisioning.recommended_apps import RecommendedApps
    libraries = [RecommendedApps(provisioning_uc), steam_library(), heroic_library(), EpicLibrary()]
    app_adder = AppAdder(
        StartMenuApps(), provisioning, libraries=libraries,
        arrangement=LibraryArrangement(
            DesktopLibraryPreference(), [library.launcher for library in libraries]))

    _refs: dict = {}

    def start_session() -> None:
        from infrastructure.common.qt.desktop import (
            LaunchPolicy, ProcessFacts, TileStores, TransitionFactories, build_desktop,
        )
        from domain.catalog.web_kiosk import kiosk_launch_env
        from domain.display.relaunch import AnnouncedRelaunch
        from infrastructure.common.qt.ui.wallpaper_snapshot import save_wallpaper_snapshot
        from domain.display.rescale import RescaleWhenIdle
        from infrastructure.common.qt.ui.screen_watcher import ScreenWatcher
        from infrastructure.windows.qt.log_window import LogWindow
        from infrastructure.windows.notifications.listener import WindowsNotificationSource
        from infrastructure.windows.notifications.popups import WindowsNotificationPopups

        notification_center = NotificationCenter()
        notification_source = WindowsNotificationSource()
        notification_source.on_notification(notification_center.record)

        audio_outputs = WindowsAudioOutputs()
        kasual_output = sound_follows_kasual(app, gamepad, audio_outputs)
        appearance = appearance_settings(
            look, interface_size, WindowsSystemWallpaper(), session_restart,
            lambda question, agreed: desktop.show_confirm(question, agreed), settings_bookmark)
        sound = background_sound()
        desktop = build_desktop(
            apps=load_apps(),
            gamepad=gamepad,
            window_manager=wm,
            wallpaper=appearance.wallpaper,
            appearance_settings=appearance,
            background_sound=sound,
            feedback=feedback,
            volume=volume,
            brightness=brightness,
            power=power,
            scheduler=QtScheduler(),
            process_manager=process_manager,
            launch_policy=LaunchPolicy(env=lambda app: kiosk_launch_env(
                app.kiosk_window_class,
                lambda: save_wallpaper_snapshot(desktop.wallpaper_in_sight(), Path(gettempdir())))),
            notifications=notification_center,
            notification_popups=WindowsNotificationPopups(),
            network_control=WindowsNetworkControl(),
            displays=display_selection,
            audio_outputs=audio_outputs,
            audio_output=kasual_output,
            autostart=autostart,
            tile_stores=TileStores(order=DesktopTileOrderStore(),
                                   settings=DesktopTileSettingsStore(),
                                   pinning=WindowsAppPinning()),
            surface=surface,
            process_facts=ProcessFacts(parent_of=parent_pid, runs=is_program_running,
                                       is_game_pid=RtssAppProbe().is_3d_app),
            app_adder=app_adder,
            transition_factories=TransitionFactories(
                hide=lambda wm, pm, cede, withdraw: WindowsLaunchHide.build(
                    wm, pm, on_cede=lambda: surface.give_way_to_launch(cede),
                    on_hide=lambda: surface.give_way_to_launch(withdraw)),
                show=lambda wm, pm, on_show: DeferredShow(wm, pm, on_show=on_show),
                cede_depth=lambda wm, pm, on_sink, on_reveal: CedeDepthWatcher(
                    wm, pm, on_sink=on_sink, on_reveal=on_reveal)),
            power_preference=power_preference,
            clock=ClockDisplay(DesktopClockPreference()),
            recall_shortcut=recall_shortcut,
            library_shortcut_preference=DesktopLibraryShortcutPreference(),
            updates=updates,
        )
        restart_curtain.draw_from(lambda: still_frame_of(desktop))
        appearance.wallpaper.on_change(desktop.wear_wallpaper)
        sound.on_change(desktop.hear_background_sound)
        keyboard.let_escape_mean(desktop.escape_meaning)
        draw_the_controls_in_hand(gamepad, keyboard, desktop, pad_connected=gamepad.is_connected())
        draw_the_menu_shortcut(gamepad, desktop)

        log_window = LogWindow(log_file=str(log_file))
        tray = build_tray(
            feedback=feedback, desktop=desktop, log_viewer=log_window,
            version=version, gamepad=gamepad, displays=display_selection,
            quit_fn=app.quit, keep_alive=lambda o: _refs.__setitem__("about", o),
        )
        rescale = RescaleWhenIdle(
            lambda: kasual_desktop_scale_is_stale(app, interface_size.worn_tile_share),
            process_manager, AnnouncedRelaunch(tray, QtScheduler(), session_restart))
        ScreenWatcher(rescale.rescale_if_needed, parent=app)

        hud = WindowsRtssHudControl()
        controller = build_controller(
            gamepad=gamepad, desktop=desktop, tray=tray, wm=wm,
            power=power, hud=hud, sound=kasual_output,
        )
        _refs.update(desktop=desktop, tray=tray, controller=controller)

        from infrastructure.windows.desktop_remote import DesktopRemotePipe
        DesktopRemotePipe(show=greeted_show(feedback, desktop),
                          hide=minimize_if_visible(desktop),
                          show_menu=controller.show_menu, hide_menu=controller.hide_menu,
                          toggle_menu=controller.toggle_menu,
                          quit=quit_once_answered(app), parent=app)

        from domain.input.menu_shortcut import menu_shortcut_of
        from infrastructure.windows.apps_pipe import AppsPipe
        AppsPipe(lambda: menu_shortcut_of(gamepad.shortcut_in_effect()), parent=app)

        no_screensaver_while_shown(app, desktop, WindowsScreenSaverInhibitor())
        wire_notification_badge(notification_source, desktop)
        tell_about_new_versions(app, updates, notification_center, desktop)
        _refs["notification_source"] = notification_source
        start_once_running_stop_on_quit(app, notification_source)

        from domain.network.polling import PollingNetworkMonitor
        network_monitor = PollingNetworkMonitor(WindowsNetworkProbe(), QtScheduler())
        network_monitor.on_changed(desktop.update_network_status)
        desktop.update_network_status(network_monitor.current())
        _refs["network_monitor"] = network_monitor
        start_once_running_stop_on_quit(app, network_monitor)

        if test_api_enabled():
            from infrastructure.common.qt.shell_test_api import ShellTestApi
            from infrastructure.windows.introspection import ShellIntrospectionPipe
            ShellIntrospectionPipe(ShellTestApi(desktop, hud), parent=app)

        if settings_place_before_restart is not None:
            desktop.return_to_settings(settings_place_before_restart)
        restart_curtain.lift_once_drawn(desktop)
        wm.start_periodic_refresh(3000)
        app.aboutToQuit.connect(desktop.leave_for_good)
        app.aboutToQuit.connect(controller.shutdown)
        app.aboutToQuit.connect(log_window.close)
        offer_background_hint(tray, desktop)
        logger.info("Kasual Desktop running (background; waiting for gamepad)")

    run_onboarding_or_start(
        provisioning, provisioning_uc, gamepad, feedback, start_session,
        first_run_switches(autostart, updates),
        keep_alive=lambda o: _refs.__setitem__("onboarding", o),
    )

    app.aboutToQuit.connect(lambda: (wm.close(), gamepad.shutdown()))

    exit_code = app.exec()
    session_restart.hand_over_if_requested()
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
