"""The launcher's ordered catalog of configured apps.

Ordering is a domain rule: apps appear by ascending ``X-Kasual-Order``, entries
without one fall to the end, ties broken by ``source``.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

from domain.catalog.app import App
from domain.input.vocabulary import TileTrigger


@dataclass(frozen=True)
class AppCatalog(Sequence[App]):
    """The ordered catalog of configured apps. Immutable; index/len/iterate."""

    apps: tuple[App, ...] = ()

    @classmethod
    def from_entries(cls, entries: Iterable[tuple[int, str, App]]) -> "AppCatalog":
        ordered = sorted(entries, key=lambda e: (e[0], e[1]))
        return cls(tuple(app for _, _, app in ordered))

    def swapped(self, i: int, j: int) -> "AppCatalog":
        apps = list(self.apps)
        apps[i], apps[j] = apps[j], apps[i]
        return AppCatalog(tuple(apps))

    def appended(self, app: App) -> "AppCatalog":
        return AppCatalog((*self.apps, app))

    def removed(self, index: int) -> "AppCatalog":
        apps = list(self.apps)
        del apps[index]
        return AppCatalog(tuple(apps))

    def with_color(self, index: int, color: str) -> "AppCatalog":
        apps = list(self.apps)
        apps[index] = replace(apps[index], color=color)
        return AppCatalog(tuple(apps))

    def with_recall_trigger(self, index: int, trigger: TileTrigger) -> "AppCatalog":
        apps = list(self.apps)
        apps[index] = replace(apps[index], recall_menu_trigger=trigger)
        return AppCatalog(tuple(apps))

    def with_minimize_on_launch(self, index: int, on: bool) -> "AppCatalog":
        apps = list(self.apps)
        apps[index] = replace(apps[index], minimizes_on_launch=on)
        return AppCatalog(tuple(apps))

    def __getitem__(self, index):
        return self.apps[index]

    def __len__(self) -> int:
        return len(self.apps)
