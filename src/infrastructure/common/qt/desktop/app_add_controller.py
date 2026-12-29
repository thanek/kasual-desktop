from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from domain.catalog.library_games import seat_among_favorites
from domain.catalog.live_catalog import LiveCatalog
from domain.input.pad_control import PadControl
from domain.navigation import hints as home_hints
from domain.provisioning.add_apps import AppAdder, AppOffer
from domain.provisioning.candidate import CandidateApp
from domain.shared.feedback import Cue, Feedback
from domain.shell.open_overlays import OpenOverlays
from infrastructure.common.qt.background_lookup import BackgroundLookup
from infrastructure.common.qt.overlays.add_app_overlay import AddAppOverlay

if TYPE_CHECKING:
    from .hint_bar import HintBar
    from .tile_bar import TileBar


class AppAddController:
    def __init__(
        self,
        apps: LiveCatalog,
        app_adder: AppAdder | None,
        gamepad: PadControl,
        feedback: Feedback,
        tilebar: TileBar,
        overlays: OpenOverlays,
        hint_bar: HintBar,
        restore_hints: Callable[[], None],
        lookup: BackgroundLookup | None = None,
    ) -> None:
        self._apps = apps
        self._app_adder = app_adder
        self._gamepad = gamepad
        self._feedback = feedback
        self._tilebar = tilebar
        self._overlays = overlays
        self._hint_bar = hint_bar
        self._restore_hints = restore_hints
        self._lookup = lookup or BackgroundLookup()
        self._picker: AddAppOverlay | None = None

    def show(self) -> None:
        if self._app_adder is None or self._picker is not None or self._lookup.is_running:
            return
        self._tilebar.show_picker_on_its_way(True)
        self._lookup.start(self._app_adder.offer, then=self._open)

    def abandon(self) -> None:
        self._lookup.abandon()

    def _open(self, offer: AppOffer | None) -> None:
        self._open_picker(offer)
        self._tilebar.show_picker_on_its_way(False)

    def _open_picker(self, offer: AppOffer | None) -> None:
        if offer is None or offer.is_empty():
            self._feedback.play(Cue.EXIT)
            return
        self._picker = AddAppOverlay(
            self._gamepad, self._feedback, offer,
            is_on=self._is_pinned, flip=self._flip, on_close=self._forget,
        )
        self._overlays.register(self._picker)
        self._hint_bar.show_hints(home_hints.ADD_APP)

    def _is_pinned(self, candidate: CandidateApp) -> bool:
        return self._app_adder.is_pinned(candidate, self._apps.catalog)

    def _flip(self, candidate: CandidateApp) -> None:
        if self._is_pinned(candidate):
            index = self._app_adder.unpin(candidate, self._apps.catalog)
            if index is not None:
                self._tilebar.unpin_app(index)
        else:
            app = self._app_adder.pin(candidate)
            if app is not None:
                seat_among_favorites(self._tilebar, self._apps, candidate, app)

    def _forget(self) -> None:
        self._overlays.forget(self._picker)
        self._picker = None
        self._restore_hints()

    def cancel(self) -> None:
        self._lookup.abandon()
        self._tilebar.show_picker_on_its_way(False)
        self._picker = None
