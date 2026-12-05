from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from domain.catalog.app import App
from domain.provisioning.candidate import CandidateApp
from domain.provisioning.catalog import is_pinned, order_for_adding, pinned_index
from domain.provisioning.ports import InstalledApps, PinnedApps


class StarterApps(Protocol):
    def candidates(self) -> list[CandidateApp]: ...


@dataclass(frozen=True)
class AppOffer:
    recommended: list[CandidateApp]
    others: list[CandidateApp]

    def is_empty(self) -> bool:
        return not self.recommended and not self.others


class AppAdder:
    def __init__(self, installed: InstalledApps, starters: StarterApps, store: PinnedApps) -> None:
        self._installed = installed
        self._starters = starters
        self._store = store

    def offer(self) -> AppOffer:
        recommended = sorted(self._starters.candidates(), key=lambda c: c.order)
        others = [c for c in self._installed.scan()
                  if not any(_same_app(c.app, starter.app) for starter in recommended)]
        return AppOffer(recommended, order_for_adding(others))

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


def _same_app(installed: App, starter: App) -> bool:
    return bool(set(installed.window_match_keys) & set(starter.window_match_keys))
