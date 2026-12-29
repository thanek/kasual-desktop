"""Assembles the Desktop widget together with its domain coordinators.

Parts first, then the widget showing them, then the coordinators driving both;
``Desktop.attach`` comes last, so no handler fires with a coordinator unset.
"""

from domain.catalog.app import App
from domain.catalog.app_pinner import AppPinner
from domain.catalog.library_games import LibraryGames
from domain.catalog.catalog import AppCatalog
from domain.catalog.live_catalog import LiveCatalog
from domain.catalog.tile_settings_editor import TileSettingsEditor
from domain.catalog.window_rules import ProcessTree
from domain.input.pad_control import PadControl
from domain.input.recall_shortcut import RecallShortcut, UnsavedRecallShortcut
from domain.provisioning.library_shortcuts import (
    LibraryShortcutPreference, LibraryShortcuts, UnsavedLibraryShortcuts,
)
from domain.audio.kasual_output import OutputPicker
from domain.audio.output import AudioOutputs
from domain.display.selection import DisplaySelection
from domain.lifecycle.app_lifecycle import AppLifecycle
from domain.lifecycle.foreground_inspector import ForegroundInspector
from domain.lifecycle.foreign_windows import ForeignWindows
from domain.lifecycle.launch_transitions import (
    CedeDepthFactory, HideFactory, LaunchTransitions, ShowFactory,
)
from domain.lifecycle.process_manager import ProcessManager
from domain.lifecycle.prompts import LocalizedPrompts
from domain.lifecycle.window_manager import WindowManager
from domain.menu.dispatcher import TileMenuDispatcher
from domain.menu.ports import AppPinning, TileSettingsStore, TileOrderStore
from domain.navigation.focus_navigator import FocusNavigator
from domain.navigation.tile_mover import TileMover
from domain.network.control import NetworkControl
from domain.notifications.center import NotificationCenter
from domain.notifications.popups import NotificationPopups
from domain.provisioning.add_apps import AppAdder
from domain.shared.feedback import Feedback
from domain.shared.scheduler import Scheduler
from domain.shell.desktop import Desktop as DesktopCoordinator
from domain.shell.home_actions import HomeActions
from domain.shell.home_chrome import HomeChrome
from domain.shell.open_overlays import OpenOverlays
from domain.appearance.wallpaper import WornWallpaper
from domain.audio.background_sound import BackgroundSoundSelection
from domain.system.action_view import make_action_confirm
from domain.system.actions import ActionDeps
from domain.appearance.settings import AppearanceSettings
from domain.setup.readiness import SetupReadiness
from domain.system.autostart import Autostart
from domain.updates.watch import UpdateWatch
from domain.system.clock_display import ClockDisplay
from domain.system.power_control import PowerControl
from domain.system.power_menu import PowerMenu
from domain.system.power_preference import PowerPreference
from domain.system.runner import ActionRunner
from domain.system.volume import VolumeControl
from domain.system.brightness import BrightnessControl

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from .desktop import Desktop
from .desktop_parts import make_desktop_parts
from .dialog_host_controller import DialogHostController
from .home_surface import HomeSurface
from .power_popover_controller import PowerPopoverController
from .setup_check_controller import GamepadAccessCheck
from .surface import DesktopSurface


@dataclass(frozen=True)
class ProcessFacts:
    parent_of: Callable[[int], int | None] = lambda _pid: None
    group_of: Callable[[int], int | None] = lambda _pid: None
    runs: Callable[[str], bool] = lambda _process_name: False
    is_game_pid: Callable[[int], bool] = lambda _pid: False


@dataclass(frozen=True)
class TransitionFactories:
    hide: HideFactory | None = None
    show: ShowFactory | None = None
    cede_depth: CedeDepthFactory | None = None


@dataclass(frozen=True)
class TileStores:
    order: TileOrderStore
    settings: TileSettingsStore
    pinning: AppPinning


@dataclass(frozen=True)
class LaunchPolicy:
    env: Callable[[App], Mapping[str, str]] = lambda _app: {}
    refusal: Callable[[App], str | None] = lambda _app: None


def build_desktop(
    *,
    apps: AppCatalog,
    gamepad: PadControl,
    window_manager: WindowManager,
    wallpaper: WornWallpaper,
    feedback: Feedback,
    volume: VolumeControl,
    brightness: BrightnessControl,
    power: PowerControl,
    scheduler: Scheduler,
    process_manager: ProcessManager,
    notifications: NotificationCenter,
    notification_popups: NotificationPopups,
    network_control: NetworkControl,
    displays: DisplaySelection,
    audio_outputs: AudioOutputs,
    audio_output: OutputPicker,
    tile_stores: TileStores,
    autostart: Autostart | None = None,
    appearance_settings: AppearanceSettings | None = None,
    background_sound: BackgroundSoundSelection | None = None,
    surface: DesktopSurface | None = None,
    transition_factories: TransitionFactories = TransitionFactories(),
    process_facts: ProcessFacts = ProcessFacts(),
    app_adder: AppAdder | None = None,
    gamepad_access: GamepadAccessCheck | None = None,
    power_preference: PowerPreference | None = None,
    launch_policy: LaunchPolicy = LaunchPolicy(),
    hud_setup: SetupReadiness | None = None,
    clock: ClockDisplay | None = None,
    recall_shortcut: RecallShortcut | None = None,
    library_shortcut_preference: LibraryShortcutPreference = UnsavedLibraryShortcuts(),
    updates: UpdateWatch | None = None,
) -> Desktop:
    recall_shortcut = recall_shortcut or RecallShortcut(UnsavedRecallShortcut())
    library_shortcuts = LibraryShortcuts(library_shortcut_preference, recall_shortcut)
    processes = ProcessTree(process_facts.parent_of, process_facts.group_of, process_facts.runs)
    # Shared: the widget registers/forgets overlays; the coordinator pauses/
    # resumes the group as the surface hides and returns.
    overlays = OpenOverlays()
    # Mutable in place, so a tile reorder/recolour is seen by the lifecycle and
    # deferred hide too.
    live_apps = LiveCatalog(apps, library_shortcuts.trigger_over)
    # Bound further down; the header acts only once the Desktop is attached.
    parts = make_desktop_parts(
        live_apps, process_manager, processes, surface, clock,
        on_header_action=lambda action: home_actions.open_header_action(action),
    )
    widget = Desktop(
        parts=parts,
        apps=live_apps,
        gamepad=gamepad,
        window_manager=window_manager,
        wallpaper=wallpaper,
        feedback=feedback,
        process_manager=process_manager,
        notifications=notifications,
        network_control=network_control,
        displays=displays,
        audio_output=audio_output,
        overlays=overlays,
        autostart=autostart,
        appearance_settings=appearance_settings,
        background_sound=background_sound,
        app_adder=app_adder,
        gamepad_access=gamepad_access,
        hud_setup=hud_setup,
        clock=clock,
        recall_shortcut=recall_shortcut,
        library_shortcuts=library_shortcuts,
        updates=updates,
    )

    nav = FocusNavigator(
        parts.tilebar, parts.header,
        on_tile_menu=widget.show_tile_popover, feedback=feedback,
        gamepad=gamepad,
        hint_bar=parts.hintbar,
        on_topbar_menu=widget.show_topbar_power_menu,
        shelves=parts.shelves,
        on_shelf_menu=widget.show_shelf_menu,
        page=parts.page,
    )
    # Paint the initial hints before the Desktop is ever shown, so the bar is
    # never blank on first appearance.
    nav.render()

    tile_mover = TileMover(
        view=parts.tilebar, store=tile_stores.order, gamepad=gamepad, feedback=feedback,
        hint_bar=parts.hintbar, restore_hints=nav.render,
    )

    # on_show fires long after ``lifecycle`` below is bound.
    transitions = LaunchTransitions.build(
        window_manager, process_manager,
        on_cede=widget.hide_view,        # stay on TOP, Keyboard.NONE
        on_hide=widget.withdraw_view,    # truly unmap
        on_show=lambda: lifecycle.on_app_windows_gone(),
        on_sink=widget.sink_view,
        on_reveal=widget.reveal_view,
        hide_factory=transition_factories.hide,
        show_factory=transition_factories.show,
        cede_depth_factory=transition_factories.cede_depth,
    )
    # Read-only foreground/game introspection, split off the coordinator.
    inspector = ForegroundInspector(
        foreground=parts.state.foreground,
        window_manager=window_manager,
        apps=live_apps,
        app_manager=process_manager,
        is_game_pid=process_facts.is_game_pid,
    )
    # Launch/restore/close/exit orchestration lives off the widget in a
    # testable coordinator; the Desktop is just its DesktopView.
    foreign_windows = ForeignWindows(window_manager, process_manager, processes)
    lifecycle = AppLifecycle(
        view=widget,
        gamepad=gamepad,
        window_manager=window_manager,
        app_manager=process_manager,
        apps=live_apps,
        foreground=parts.state.foreground,
        transitions=transitions,
        tilebar=parts.tilebar,
        pad_handler=nav.handle_pad,
        scheduler=scheduler,
        feedback=feedback,
        prompts=LocalizedPrompts(),
        inspector=inspector,
        is_paused=widget.is_paused,
        is_put_away=lambda: parts.state.is_put_away,
        launch_env=launch_policy.env,
        launch_refusal=launch_policy.refusal,
        processes=processes,
        foreign_windows=foreign_windows,
    )
    # Coordinates show/pause/resume of the Desktop surface (the widget = view).
    desktop_coordinator = DesktopCoordinator(
        state=parts.state, view=widget, feedback=feedback, overlays=overlays,
        bring_back_foreign_windows=foreign_windows.bring_back,
    )
    action_runner = ActionRunner(
        ActionDeps(desktop=widget, power=power),
        make_action_confirm(widget.show_confirm),
    )

    # ``tile_menu`` and ``chrome`` are assigned further down; their lambdas only
    # run at runtime, long after attach.
    dialogs = DialogHostController(
        gamepad, feedback, overlays, parts.hintbar, nav,
        parts.surface, parts.tilebar,
        TileSettingsEditor(live_apps, tile_stores.settings, library_shortcuts), widget,
        on_tile_select=lambda item: tile_menu.dispatch(item),
        sync_hint_visibility=lambda: chrome.sync(),
    )

    power_menu = None
    home_surface = None
    power_popover = None
    if power_preference is not None:
        power_menu = PowerMenu(
            ActionDeps(desktop=widget, power=power),
            power_preference,
            make_action_confirm(widget.show_confirm),
        )
    home_actions = HomeActions(action_runner, power_menu)
    if power_menu is not None:
        home_surface = HomeSurface(
            gamepad, feedback, volume, brightness, power_menu, audio_outputs,
            parts.header,
            on_action=home_actions.menu_pick,
            on_power_chooser=lambda: power_popover.open_header_chooser(),
            begin_hints=lambda: chrome.begin_overlay_hints(),
            set_hints=lambda h: chrome.set_overlay_hints(h),
            end_hints=lambda: chrome.end_overlay_hints(),
            gamepad_access_needed=_gamepad_access_needed(gamepad_access),
        )
        home_surface.install_surface()
        power_popover = PowerPopoverController(
            power_menu, gamepad, feedback, parts.header,
            home_surface, nav, parts.hintbar, overlays,
        )

    chrome = HomeChrome(
        is_desktop_visible=widget.is_visible,
        home_surface=home_surface,
        hintbar=parts.hintbar,
        header=parts.header,
        notifications=notifications,
        notification_popups=notification_popups,
        render_screen_hints=nav.render,
        dismiss_overlays=widget.dismiss_overlays,
        show_notifications_view=widget.show_notifications_view,
        power_preference=power_preference,
    )
    chrome.refresh_power_default()

    library_games = LibraryGames(
        live_apps, parts.tilebar,
        pin=app_adder.pin if app_adder is not None else lambda _game: None,
        activate=widget.activate_tile, close=lifecycle.request_close_app, feedback=feedback,
    )
    tile_menu = TileMenuDispatcher(
        dispatch_lifecycle=lifecycle.dispatch_tile_action,
        mover=tile_mover,
        pinner=AppPinner(parts.tilebar, tile_stores.pinning, feedback),
        show_settings=dialogs.show_tile_settings,
        confirm=widget.show_confirm,
        prompts=LocalizedPrompts(),
        library=library_games,
    )

    widget.attach(
        nav=nav,
        lifecycle=lifecycle,
        desktop_coordinator=desktop_coordinator,
        tile_mover=tile_mover,
        dialogs=dialogs,
        chrome=chrome,
        tile_menu=tile_menu,
        library_games=library_games,
        home_surface=home_surface,
        power_popover=power_popover,
    )
    return widget


def _gamepad_access_needed(gamepad_access: GamepadAccessCheck | None) -> Callable[[], bool]:
    if gamepad_access is None:
        return lambda: False
    return lambda: not gamepad_access.gate.is_ready()
