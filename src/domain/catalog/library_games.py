"""Playing a library game, and keeping one among the favorites."""

from collections.abc import Callable
from dataclasses import replace
from typing import Protocol

from domain.catalog.app import App, ORDER_DEFAULT
from domain.catalog.app_status import AppStatus
from domain.catalog.live_catalog import LiveCatalog
from domain.catalog.target import AppTarget, LibraryTarget, app_target
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.catalog import pinned_index
from domain.shared.feedback import Cue, Feedback


class FavoriteSeats(Protocol):
    def pin_launched(self, index: int, app: App) -> None: ...
    def add_app(self, app: App) -> None: ...


class FavoritesView(FavoriteSeats, Protocol):
    def show_launched(self, app: App) -> int: ...
    def is_running(self, index: int) -> bool: ...
    def status(self, index: int) -> AppStatus: ...


class LibraryGames:
    def __init__(self, apps: LiveCatalog, favorites: FavoritesView,
                 pin: Callable[[CandidateApp], App | None],
                 activate: Callable[[AppTarget], None], close: Callable[[AppTarget], None],
                 feedback: Feedback) -> None:
        self._apps = apps
        self._favorites = favorites
        self._pin = pin
        self._activate = activate
        self._close = close
        self._feedback = feedback

    def target(self, game: CandidateApp) -> LibraryTarget:
        return LibraryTarget(game, favorite=pinned_index(game, self._apps.catalog) is not None,
                             running=self.is_running(game))

    def is_running(self, game: CandidateApp) -> bool:
        index = pinned_index(game, self._apps)
        return index is not None and self._favorites.is_running(index)

    def status(self, game: CandidateApp) -> AppStatus:
        index = pinned_index(game, self._apps)
        return AppStatus.IDLE if index is None else self._favorites.status(index)

    def play(self, game: CandidateApp) -> None:
        index = pinned_index(game, self._apps)
        if index is None:
            index = self._favorites.show_launched(replace(game.app, id=game.key))
        self._activate(self._instance(index))

    def close(self, game: CandidateApp) -> None:
        index = pinned_index(game, self._apps)
        if index is not None:
            self._close(self._instance(index))

    def _instance(self, index: int) -> AppTarget:
        return app_target(index, self._apps[index], pinned=self._apps.is_pinned(index))

    def add_to_favorites(self, game: CandidateApp) -> None:
        if self.target(game).favorite:
            return
        app = self._pin(game)
        if app is None:
            self._feedback.play(Cue.EXIT)
            return
        seat_among_favorites(self._favorites, self._apps, game, app)
        self._feedback.play(Cue.SELECT)

    def keep_launched(self, target: AppTarget) -> None:
        app = self._apps[target.index]
        self.add_to_favorites(CandidateApp(key=app.id, app=app, order=ORDER_DEFAULT, default_selected=False))


def seat_among_favorites(favorites: FavoriteSeats, apps: LiveCatalog, candidate: CandidateApp,
                         app: App) -> None:
    launched = pinned_index(candidate, apps)
    if launched is None:
        favorites.add_app(app)
    else:
        favorites.pin_launched(launched, app)
