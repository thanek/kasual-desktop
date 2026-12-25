"""The pieces the Desktop shows and the coordinators drive, made before either of them."""

from collections.abc import Callable
from dataclasses import dataclass

from domain.catalog.live_catalog import LiveCatalog
from domain.catalog.window_rules import ProcessTree
from domain.lifecycle.process_manager import ProcessManager
from domain.shell.desktop_state import DesktopState
from domain.system.clock_display import ClockDisplay
from infrastructure.common.qt.overlays.home_header import HomeHeader
from infrastructure.common.qt.overlays.home_menu_content import CARD_WIDTH
from infrastructure.common.qt.ui import styles
from infrastructure.common.qt.ui.effects.focus_trail import FocusTrail
from infrastructure.common.qt.ui.hover import ParkedCursorGate
from infrastructure.common.qt.ui.scenery import Scenery

from .heartbeat import Heartbeat
from .hint_bar import HintBar
from .library_shelves import LibraryShelves
from .shelf_page import ShelfPage
from .surface import DesktopSurface, PlainSurface
from .tile_bar import TileBar


@dataclass(frozen=True)
class DesktopParts:
    state: DesktopState
    surface: DesktopSurface
    scenery: Scenery
    heartbeat: Heartbeat
    header: HomeHeader
    tilebar: TileBar
    shelves: LibraryShelves
    page: ShelfPage
    hintbar: HintBar


def make_desktop_parts(
    apps: LiveCatalog,
    process_manager: ProcessManager,
    processes: ProcessTree,
    surface: DesktopSurface | None,
    clock: ClockDisplay | None,
    on_header_action: Callable[[str], None],
) -> DesktopParts:
    state = DesktopState()
    scenery = Scenery(None, styles.colors().backdrop)
    heartbeat = Heartbeat()
    trail = FocusTrail()
    hover_gate = ParkedCursorGate()
    tilebar = TileBar(apps, process_manager, processes=processes, scenery=scenery,
                      hover_gate=hover_gate, trail=trail, heartbeat=heartbeat,
                      on_launch_ended=state.foreground.clear_if_app)
    shelves = LibraryShelves(scenery, hover_gate, trail, heartbeat)
    return DesktopParts(
        state=state,
        surface=surface or PlainSurface(),
        scenery=scenery,
        heartbeat=heartbeat,
        header=HomeHeader(on_header_action, CARD_WIDTH, trail, clock),
        tilebar=tilebar,
        shelves=shelves,
        page=ShelfPage(tilebar, shelves),
        hintbar=HintBar(),
    )
