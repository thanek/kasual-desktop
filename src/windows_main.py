#!/usr/bin/env python3
"""Windows entry point for Kasual Desktop, wiring the shared Desktop onto Windows adapters."""

import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))

logger = logging.getLogger(__name__)


def main():
    from PyQt6.QtWidgets import QApplication

    from session import (
        build_controller, build_tray, draw_the_controls_in_hand, follow_chosen_display,
        run_onboarding_or_start, setup_logging, start_once_running_stop_on_quit,
        wire_notification_badge,
    )

    log_dir = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "kasual-desktop"
    log_file = setup_logging(log_dir)

    app = QApplication(sys.argv)
    app.setApplicationName("Kasual Desktop")
    app.setQuitOnLastWindowClosed(False)

    from infrastructure.common.single_instance import SingleInstanceGuard
    guard = SingleInstanceGuard(log_file.parent)
    if not guard.try_lock():
        sys.exit(0)
    app.aboutToQuit.connect(guard.release)

    from infrastructure.common.qt.i18n import install_translations
    install_translations(app, str(Path(__file__).parent.parent / "locale"))

    from domain.appearance.accent import accent_color
    from infrastructure.common.catalog.preferences import (
        DesktopAccentPreference, DesktopRoundnessPreference, DesktopThemePreference,
    )
    from infrastructure.common.qt.ui import styles
    from infrastructure.common.qt.ui.theme import theme_named, with_roundness
    styles.use(with_roundness(
        theme_named(DesktopThemePreference().chosen(),
                    accent_color(DesktopAccentPreference().chosen(), None)),
        DesktopRoundnessPreference().chosen().scale))

    from version import get_version, test_api_enabled
    version = get_version()

    from infrastructure.common.qt.ui import top_surface
    from infrastructure.windows.qt.desktop_surface import WindowsDesktopSurface, TimedLaunchHide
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

    gamepad = WindowsGamepadWatcher()
    gamepad.on_pad_holder_changed(foreground_keeper.pad_holder_changed)
    foreground_keeper.watch_guide(gamepad)
    keyboard = KeyboardPad(gamepad, app)
    wm = WindowsWindowManager()
    wallpaper = WindowsSystemWallpaper()
    process_manager = WindowsAppManager()

    from infrastructure.common.audio.feedback import SoundFeedback
    feedback = SoundFeedback()
    # Not deferred: a pad connected at launch plays the START cue before a deferred init would run.
    feedback.init()

    from infrastructure.windows.power.power import WindowsPowerControl
    from infrastructure.windows.audio.outputs import NoAudioOutputs
    from domain.audio.kasual_output import KasualOutput
    from infrastructure.common.audio.patience import PollingPatience
    from infrastructure.windows.audio.volume import WindowsVolumeControl
    from infrastructure.windows.display.brightness import WindowsBrightnessControl
    from infrastructure.windows.network.network import WindowsNetworkProbe, WindowsNetworkControl
    from infrastructure.windows.catalog.app_pinning import WindowsAppPinning
    from infrastructure.windows.hud.rtss import WindowsRtssHudControl
    from infrastructure.windows.hud.rtss_shmem import RtssAppProbe
    from infrastructure.windows.proc import parent_pid
    from infrastructure.common.qt.scheduler import QtScheduler
    from domain.notifications.center import NotificationCenter
    from domain.notifications.popups import UncontrolledPopups

    power = WindowsPowerControl()
    volume = WindowsVolumeControl()
    brightness = WindowsBrightnessControl()
    from infrastructure.common.catalog.preferences import (
        DesktopBorrowedOutputMemory, DesktopClockPreference, DesktopOutputPreference,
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

    from infrastructure.windows.autostart import WindowsAutostart, command_running
    autostart = WindowsAutostart(command_running(Path(__file__).resolve()))

    provisioning = DesktopAppProvisioning()
    provisioning_uc = ProvisioningUseCase(
        provisioning,
        WindowsAppDiscovery(),
        bundled_base=str(Path(__file__).parent.parent),
    )
    from infrastructure.windows.catalog.installed_apps import WindowsInstalledApps
    app_adder = AppAdder(WindowsInstalledApps(), provisioning_uc, provisioning)

    _refs: dict = {}

    def start_session() -> None:
        from infrastructure.common.qt.desktop import (
            ProcessFacts, TileStores, TransitionFactories, build_desktop,
        )
        from infrastructure.windows.qt.log_window import LogWindow
        from infrastructure.windows.notifications.listener import WindowsNotificationSource

        notification_center = NotificationCenter()
        notification_source = WindowsNotificationSource()
        notification_source.on_notification(notification_center.record)

        kasual_output = KasualOutput(
            DesktopOutputPreference(), NoAudioOutputs(), DesktopBorrowedOutputMemory(),
            PollingPatience(within_s=0.0))
        desktop = build_desktop(
            apps=load_apps(),
            gamepad=gamepad,
            window_manager=wm,
            wallpaper=wallpaper,
            feedback=feedback,
            volume=volume,
            brightness=brightness,
            power=power,
            scheduler=QtScheduler(),
            process_manager=process_manager,
            notifications=notification_center,
            notification_popups=UncontrolledPopups(),
            network_control=WindowsNetworkControl(),
            displays=display_selection,
            audio_outputs=NoAudioOutputs(),
            audio_output=kasual_output,
            autostart=autostart,
            tile_stores=TileStores(order=DesktopTileOrderStore(),
                                   settings=DesktopTileSettingsStore(),
                                   pinning=WindowsAppPinning()),
            surface=surface,
            process_facts=ProcessFacts(parent_of=parent_pid, is_game_pid=RtssAppProbe().is_3d_app),
            app_adder=app_adder,
            # Protocol apps (ms-settings) have no window to wait on; the surface's foreground monitor returns.
            transition_factories=TransitionFactories(
                hide=lambda _wm, _pm, _on_cede, withdraw:
                    TimedLaunchHide(on_hide=lambda: surface.hide_for_launch(withdraw))),
            power_preference=power_preference,
            clock=ClockDisplay(DesktopClockPreference()),
        )
        keyboard.let_escape_mean(desktop.escape_meaning)
        draw_the_controls_in_hand(gamepad, keyboard, desktop, pad_connected=gamepad.is_connected())

        log_window = LogWindow(log_file=str(log_file))
        tray = build_tray(
            feedback=feedback, desktop=desktop, log_viewer=log_window,
            version=version, gamepad=gamepad, displays=display_selection,
            quit_fn=app.quit, keep_alive=lambda o: _refs.__setitem__("about", o),
        )
        hud = WindowsRtssHudControl()
        controller = build_controller(
            gamepad=gamepad, desktop=desktop, tray=tray, wm=wm,
            power=power, hud=hud, sound=kasual_output,
        )
        _refs.update(desktop=desktop, tray=tray, controller=controller)

        wire_notification_badge(notification_source, desktop)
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

        wm.start_periodic_refresh(3000)
        app.aboutToQuit.connect(controller.shutdown)
        app.aboutToQuit.connect(log_window.close)
        logger.info("Kasual Desktop running (background; waiting for gamepad)")

    run_onboarding_or_start(
        provisioning, provisioning_uc, gamepad, feedback, start_session, autostart,
        keep_alive=lambda o: _refs.__setitem__("onboarding", o),
    )

    app.aboutToQuit.connect(lambda: (wm.close(), gamepad.shutdown()))

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
