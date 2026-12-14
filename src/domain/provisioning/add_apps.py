from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Protocol

from domain.catalog.app import App
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.catalog import is_pinned, order_for_adding, pinned_index
from domain.provisioning.game_library import GameShelf
from domain.provisioning.library_arrangement import LibraryArrangement
from domain.provisioning.ports import GameLibrary, InstalledApps, PinnedApps


class StarterApps(Protocol):
    def candidates(self) -> list[CandidateApp]: ...


@dataclass(frozen=True)
class AppOffer:
    recommended: list[CandidateApp]
    others: list[CandidateApp]
    libraries: list[GameShelf] = field(default_factory=list)

    def is_empty(self) -> bool:
        return not self.recommended and not self.others and not self.libraries


class AppAdder:
    def __init__(self, installed: InstalledApps, starters: StarterApps, store: PinnedApps,
                 libraries: Sequence[GameLibrary] = (),
                 arrangement: LibraryArrangement | None = None) -> None:
        self._installed = installed
        self._starters = starters
        self._store = store
        self._libraries = libraries
        self._arrangement = arrangement

    @property
    def arrangement(self) -> LibraryArrangement | None:
        return self._arrangement

    def offer(self) -> AppOffer:
        recommended = sorted(self._starters.candidates(), key=lambda c: c.order)
        shelves = self._scanned_shelves()
        if self._arrangement is not None:
            shelves = self._arrangement.ordered(shelves)
        offered_above = [*recommended, *(game for shelf in shelves for game in shelf.games)]
        others = [c for c in self._installed.scan()
                  if not any(_offered_already(c.app, offered) for offered in offered_above)]
        return AppOffer(recommended, order_for_adding(others), shelves)

    def shelves(self) -> list[GameShelf]:
        shelves = self._scanned_shelves()
        return self._arrangement.shown(shelves) if self._arrangement is not None else shelves

    def library_titles_shown(self) -> bool:
        return self._arrangement is None or self._arrangement.titles_shown()

    def _scanned_shelves(self) -> list[GameShelf]:
        return [shelf for shelf in (library.shelf() for library in self._libraries) if shelf.games]

    @staticmethod
    def is_pinned(candidate: CandidateApp, apps: Sequence[App]) -> bool:
        return is_pinned(candidate, apps)

    def pin(self, candidate: CandidateApp) -> App | None:
        return self._store.append(candidate)

    def unpin(self, candidate: CandidateApp, apps: Sequence[App]) -> int | None:
        index = pinned_index(candidate, apps)
        if index is not None:
            self._store.remove(apps[index])
        return index


def _offered_already(installed: App, offered: CandidateApp) -> bool:
    return (installed.command_basename in offered.stands_in_for
            or bool(set(installed.window_match_keys) & set(offered.app.window_match_keys)))
