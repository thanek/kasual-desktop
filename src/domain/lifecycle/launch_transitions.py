"""The screen hand-off around a launch: hide, return, and ceded depth."""

from collections.abc import Callable
from dataclasses import dataclass

from domain.catalog.app import App
from domain.lifecycle.cede_depth import CedeDepth
from domain.lifecycle.launch_hide import LaunchHide
from domain.lifecycle.launch_show import LaunchShow
from domain.lifecycle.process_manager import ProcessManager
from domain.lifecycle.window_manager import WindowManager

HideFactory = Callable[
    [WindowManager, ProcessManager, Callable[[], None], Callable[[], None]], LaunchHide]
ShowFactory = Callable[[WindowManager, ProcessManager, Callable[[], None]], LaunchShow]
CedeDepthFactory = Callable[
    [WindowManager, ProcessManager, Callable[[bool], None], Callable[[bool], None]], CedeDepth]


class _NothingToWaitFor:
    is_armed = False
    has_seen_window = False

    def arm(self, app: App) -> None:
        pass

    def cancel(self) -> None:
        pass


class _ImmediateHide(_NothingToWaitFor):
    def __init__(self, on_cede: Callable[[], None]) -> None:
        self._on_cede = on_cede

    def arm(self, app: App) -> None:
        self._on_cede()


@dataclass(frozen=True)
class LaunchTransitions:
    hide: LaunchHide
    show: LaunchShow
    cede_depth: CedeDepth

    @classmethod
    def build(
        cls,
        window_manager: WindowManager,
        process_manager: ProcessManager,
        *,
        on_cede: Callable[[], None],
        on_hide: Callable[[], None],
        on_show: Callable[[], None],
        on_sink: Callable[[bool], None],
        on_reveal: Callable[[bool], None],
        hide_factory: HideFactory | None = None,
        show_factory: ShowFactory | None = None,
        cede_depth_factory: CedeDepthFactory | None = None,
    ) -> "LaunchTransitions":
        return cls(
            hide=(hide_factory(window_manager, process_manager, on_cede, on_hide)
                  if hide_factory is not None else _ImmediateHide(on_cede)),
            show=(show_factory(window_manager, process_manager, on_show)
                  if show_factory is not None else _NothingToWaitFor()),
            cede_depth=(cede_depth_factory(window_manager, process_manager, on_sink, on_reveal)
                        if cede_depth_factory is not None else _NothingToWaitFor()),
        )
