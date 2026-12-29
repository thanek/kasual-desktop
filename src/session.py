"""Session wiring identical on both composition roots (`main.py`, `windows_main.py`)."""

import faulthandler
import logging
import os
import time
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QWidget

from application import Application
from domain.audio.kasual_output import KasualOutput
from domain.audio.output import AudioOutputs
from domain.display.display import DisplayPlacement
from domain.display.selection import DisplaySelection
from domain.input.controls_in_hand import ControlsInHand, GlyphsView
from domain.input.gamepad_signals import GamepadSignals
from domain.input.menu_shortcut import MenuShortcutView, menu_shortcut_of
from domain.input.pointer_hiding import PointerHiding
from domain.notifications.center import NotificationCenter
from domain.notifications.notifier import DesktopNotifier
from domain.notifications.popups import NotificationPopups
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.provisioning import needs_provisioning
from domain.shared.feedback import Cue
from domain.shared.switch import OfferedSwitch
from domain.shell.background_hint import BackgroundHint, DesktopPresence
from domain.system.actions import ActionDeps
from domain.system.autostart import Autostart, autostart_label
from domain.updates.view import new_version_notification, updates_label
from domain.updates.watch import UpdateWatch
from infrastructure.common.qt.overlays.about_overlay import AboutOverlay
from infrastructure.common.qt.overlays.onboarding_overlay import OnboardingOverlayFactory
from infrastructure.common.audio.background import AudioWorker, BackgroundKasualOutput
from infrastructure.common.audio.patience import PollingPatience
from infrastructure.common.catalog.preferences import (
    DesktopBackgroundHintMemory, DesktopBorrowedOutputMemory, DesktopDisplayPreference,
    DesktopOutputPreference, DesktopUpdateMemory,
)
from infrastructure.common.display.screensaver import ScreenSaverHold, VisibilityInhibitor
from infrastructure.common.qt.background_lookup import BackgroundLookup
from infrastructure.common.qt.scheduler import QtScheduler
from infrastructure.common.qt.ui.curtain_window import StillFrame
from infrastructure.common.qt.ui.keyboard_pad import KeyboardPad
from infrastructure.common.qt.ui.screen_placement import QtDisplays
from infrastructure.common.qt.ui.screen_watcher import ScreenWatcher
from infrastructure.common.qt.ui.target_screen import target_screen
from infrastructure.common.qt.ui.tray import SystemTray, TrayIconFor, glyph_icon
from infrastructure.common.updates.github_releases import GitHubReleases
from version import is_packaged

logger = logging.getLogger(__name__)

_LOG_FMT      = "%(asctime)s  [%(name)-22s]  %(levelname)-8s  %(message)s"
_LOG_DATE_FMT = "%Y-%m-%d %H:%M:%S"

_AUDIO_RETURNS_AFTER_RESUME_WITHIN_S = 15.0

_no_keep_alive: Callable[[object], None] = lambda _obj: None


def setup_logging(log_dir: Path) -> Path:
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "kasual.log"

    fmt = logging.Formatter(_LOG_FMT, datefmt=_LOG_DATE_FMT)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(fmt)
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(fmt)

    level = logging.DEBUG if os.environ.get("KASUAL_DEBUG") else logging.INFO
    logging.basicConfig(level=level, handlers=[stream_handler, file_handler])
    _dump_python_stacks_on_fatal_signals(log_file)
    return log_file


# Never closed: faulthandler writes to it from a signal handler, after Python has stopped.
_crash_log = None


def _dump_python_stacks_on_fatal_signals(log_file: Path) -> None:
    global _crash_log
    try:
        _crash_log = open(log_file, "a", encoding="utf-8", buffering=1)
        faulthandler.enable(file=_crash_log, all_threads=True)
    except OSError as exc:
        logger.warning("Could not arm the crash handler: %s", exc)


def run_onboarding_or_start(
    provisioning,
    provisioning_uc,
    gamepad,
    feedback,
    start_session: Callable[[], None],
    switches: Sequence[OfferedSwitch] = (),
    keep_alive: Callable[[object], None] = _no_keep_alive,
) -> None:
    if not needs_provisioning(provisioning):
        start_session()
        return

    def complete_onboarding(chosen: list[CandidateApp]) -> None:
        provisioning_uc.complete(chosen)
        for switch in switches:
            switch.apply()
        DesktopBackgroundHintMemory().forget()
        start_session()

    logger.info("First run — showing onboarding")
    onboarding = OnboardingOverlayFactory(gamepad, feedback).create()
    keep_alive(onboarding)
    onboarding.present(
        provisioning_uc.candidates(),
        on_confirm=complete_onboarding,
        switches=switches,
    )


def first_run_switches(autostart: Autostart | None, updates: UpdateWatch) -> list[OfferedSwitch]:
    startup = [OfferedSwitch(autostart_label(), autostart)] if autostart is not None else []
    return [*startup, OfferedSwitch(updates_label(), updates)]


def update_watch(version: str) -> UpdateWatch:
    return UpdateWatch(version, GitHubReleases(), DesktopUpdateMemory(), BackgroundLookup(), QtScheduler(),
                       time.time, looks_by_itself=is_packaged())


def tell_about_new_versions(app: QApplication, updates: UpdateWatch, notifications: NotificationCenter,
                            desktop) -> None:
    def tell(version: str) -> None:
        notifications.record(new_version_notification(version, datetime.now()))
        desktop.refresh_notification_badge()

    updates.on_new_version(tell)
    start_once_running_stop_on_quit(app, updates)


def follow_chosen_display(app: QApplication, placement: DisplayPlacement) -> DisplaySelection:
    selection = DisplaySelection(DesktopDisplayPreference(), QtDisplays(), placement)
    selection.settle()
    ScreenWatcher(selection.follow_screen_changes, parent=app)
    return selection


def greeted_show(feedback, desktop) -> Callable[[], None]:
    def show() -> None:
        feedback.play(Cue.START)
        desktop.show_desktop()
    return show


def minimize_if_visible(desktop) -> Callable[[], None]:
    def minimize() -> None:
        if desktop.is_visible():
            desktop.pause()
    return minimize


def offer_background_hint(notifier: DesktopNotifier, desktop: DesktopPresence) -> None:
    BackgroundHint(notifier, DesktopBackgroundHintMemory(), desktop, QtScheduler()).offer()


def quit_once_answered(app: QApplication) -> Callable[[], None]:
    return lambda: QTimer.singleShot(0, app.quit)


def build_tray(
    *,
    feedback,
    desktop,
    log_viewer,
    version: str,
    gamepad,
    displays: DisplaySelection,
    quit_fn: Callable[[], None],
    keep_alive: Callable[[object], None] = _no_keep_alive,
    icon_for: TrayIconFor = glyph_icon,
) -> SystemTray:
    about: AboutOverlay | None = None

    def on_about() -> None:
        nonlocal about
        if about is not None:
            return
        about = AboutOverlay(version, gamepad, feedback)
        about.gone.connect(forget_about)
        keep_alive(about)

    def forget_about() -> None:
        nonlocal about
        about = None

    return SystemTray(
        on_show=greeted_show(feedback, desktop),
        on_logs=log_viewer.open,
        on_about=on_about,
        on_quit=quit_fn,
        displays=displays,
        icon_for=icon_for,
    )


def build_controller(*, gamepad, desktop, tray, wm, power, hud, sound) -> Application:
    return Application(
        gamepad=gamepad,
        desktop=desktop,
        app_control=desktop.app_control,
        action_deps=ActionDeps(desktop=desktop, power=power),
        tray=tray,
        wm=wm,
        overlay_factory=desktop.home_overlay_factory(),
        hud=hud,
        sound=sound,
    )


def expire_popups_while_a_gamepad_drives(
    gamepad: GamepadSignals, popups: NotificationPopups,
) -> None:
    gamepad.on_connected(lambda _event: popups.expire_without_keyboard_or_mouse())
    gamepad.on_disconnected(lambda _event: popups.wait_for_keyboard_or_mouse())


def no_screensaver_while_shown(
    app: QApplication, desktop: QWidget, inhibitor: ScreenSaverHold,
) -> None:
    VisibilityInhibitor(inhibitor, parent=app).watch(desktop)
    app.aboutToQuit.connect(inhibitor.release)


def hide_idle_pointer_while_a_gamepad_drives(
    app: QApplication, gamepad: GamepadSignals, pointer: PointerHiding,
) -> None:
    gamepad.on_connected(lambda _event: pointer.hide_while_idle())
    gamepad.on_disconnected(lambda _event: pointer.keep_visible())
    app.aboutToQuit.connect(pointer.keep_visible)


def draw_the_controls_in_hand(
    gamepad: GamepadSignals, keyboard: KeyboardPad, view: GlyphsView, *, pad_connected: bool,
) -> None:
    controls = ControlsInHand(view, pad_connected=pad_connected)
    gamepad.on_connected(lambda event: controls.pad_connected(event.family))
    gamepad.on_disconnected(lambda _event: controls.pad_disconnected())
    gamepad.on_pad_used(controls.pad_used)
    keyboard.on_keys_used(controls.keys_used)


def draw_the_menu_shortcut(gamepad: GamepadSignals, view: MenuShortcutView) -> None:
    gamepad.on_shortcut_in_effect(lambda shortcut: view.show_menu_shortcut(menu_shortcut_of(shortcut)))


def still_frame_of(desktop) -> StillFrame | None:
    if not desktop.is_visible():
        return None
    screen = target_screen()
    return StillFrame(desktop.wallpaper_in_sight(), screen.name() if screen is not None else "")


def sound_follows_kasual(app: QApplication, gamepad,
                         audio_outputs: AudioOutputs) -> BackgroundKasualOutput:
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


def wire_notification_badge(source, desktop) -> None:
    source.on_notification(lambda _n: desktop.refresh_notification_badge())


def start_once_running_stop_on_quit(app: QApplication, monitor) -> None:
    QTimer.singleShot(0, monitor.start)
    app.aboutToQuit.connect(monitor.stop)
