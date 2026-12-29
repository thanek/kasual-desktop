"""The apps Kasual Desktop recommends, kept as a library beside those of games."""

from dataclasses import replace
from typing import Protocol

from domain.catalog.app import App
from domain.catalog.web_kiosk import kiosk_window_class
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.catalog import BUNDLED_WM_CLASS, STREAMING_SERVICES, with_bundled_identity
from domain.provisioning.game_library import GameShelf
from domain.provisioning.heroic_games import HEROIC_FULLSCREEN
from domain.provisioning.ports import GameLibrary
from domain.provisioning.steam_games import STEAM_IN_BIG_PICTURE
from domain.shared.i18n import translate

RECOMMENDED = "Recommended apps"

_WINDOW_CLASSES = frozenset({
    *BUNDLED_WM_CLASS.values(),
    *(kiosk_window_class((service.url,)) for service in STREAMING_SERVICES),
    kiosk_window_class(()),
})
_STORE_CLIENTS = frozenset((client.command, client.args) for client in (STEAM_IN_BIG_PICTURE, HEROIC_FULLSCREEN))


class StarterApps(Protocol):
    def candidates(self) -> list[CandidateApp]: ...


class RecommendedApps(GameLibrary):
    launcher = RECOMMENDED

    def __init__(self, starters: StarterApps) -> None:
        self._starters = starters

    def shelf(self) -> GameShelf:
        return GameShelf(RECOMMENDED, [replace(starter, app=with_bundled_identity(starter.app))
                                       for starter in self._starters.candidates()])


def is_recommended(app: App) -> bool:
    return (app.command, app.args) in _STORE_CLIENTS or with_bundled_identity(app).wm_class in _WINDOW_CLASSES


def library_name(library: str) -> str:
    return translate("Desktop", "Recommended apps") if library == RECOMMENDED else library


def library_title(library: str) -> str:
    if library == RECOMMENDED:
        return library_name(library)
    return translate("Desktop", "{0} library").format(library)
