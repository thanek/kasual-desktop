"""The shared, mutable app order every index-keyed consumer reads: the favorites, then games launched from a library."""

from collections.abc import Callable, Iterator, Sequence
from operator import attrgetter

from domain.catalog.app import App
from domain.catalog.catalog import AppCatalog
from domain.input.vocabulary import TileTrigger


class LiveCatalog(Sequence[App]):
    def __init__(self, catalog: AppCatalog,
                 trigger_over: Callable[[App], TileTrigger] = attrgetter("recall_menu_trigger")) -> None:
        self._catalog = catalog
        self.trigger_over = trigger_over
        self._launched: tuple[App, ...] = ()

    @property
    def catalog(self) -> AppCatalog:
        return self._catalog

    @property
    def pinned_count(self) -> int:
        return len(self._catalog)

    def is_pinned(self, index: int) -> bool:
        return 0 <= index < len(self._catalog)

    def swap(self, i: int, j: int) -> None:
        self._catalog = self._catalog.swapped(i, j)

    def recolour(self, index: int, color: str) -> None:
        self._catalog = self._catalog.with_color(index, color)

    def set_recall_trigger(self, index: int, trigger: TileTrigger) -> None:
        self._catalog = self._catalog.with_recall_trigger(index, trigger)

    def set_minimize_on_launch(self, index: int, on: bool) -> None:
        self._catalog = self._catalog.with_minimize_on_launch(index, on)

    def append(self, app: App) -> None:
        self._catalog = self._catalog.appended(app)

    def remove(self, index: int) -> None:
        if self.is_pinned(index):
            self._catalog = self._catalog.removed(index)
        else:
            launched = list(self._launched)
            del launched[index - len(self._catalog)]
            self._launched = tuple(launched)

    def launch(self, app: App) -> int:
        self._launched = (*self._launched, app)
        return len(self) - 1

    def pin_launched(self, index: int, app: App) -> int:
        self.remove(index)
        self.append(app)
        return self.pinned_count - 1

    def __getitem__(self, index):
        return (*self._catalog, *self._launched)[index]

    def __len__(self) -> int:
        return len(self._catalog) + len(self._launched)

    def __iter__(self) -> Iterator[App]:
        yield from self._catalog
        yield from self._launched
