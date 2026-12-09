"""Which game libraries the home screen shows, and in what order."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from domain.provisioning.game_library import GameShelf


class LibraryPreference(Protocol):
    def order(self) -> list[str]: ...
    def set_order(self, order: list[str]) -> None: ...
    def hidden(self) -> set[str]: ...
    def set_hidden(self, hidden: set[str]) -> None: ...
    def titles_shown(self) -> bool: ...
    def set_titles_shown(self, shown: bool) -> None: ...


@dataclass(frozen=True)
class ArrangedLibrary:
    launcher: str
    visible:  bool


class LibraryArrangement:
    def __init__(self, preference: LibraryPreference, supported: Sequence[str]) -> None:
        self._preference = preference
        self._supported = supported

    def libraries(self) -> list[ArrangedLibrary]:
        hidden = self._preference.hidden()
        return [ArrangedLibrary(launcher, launcher not in hidden) for launcher in self._order()]

    def flip(self, launcher: str) -> None:
        self._preference.set_hidden(self._preference.hidden() ^ {launcher})

    def titles_shown(self) -> bool:
        return self._preference.titles_shown()

    def flip_titles(self) -> None:
        self._preference.set_titles_shown(not self._preference.titles_shown())

    def can_move(self, launcher: str, step: int) -> bool:
        order = self._order()
        return 0 <= order.index(launcher) + step < len(order)

    def move(self, launcher: str, step: int) -> bool:
        if not self.can_move(launcher, step):
            return False
        order = self._order()
        here = order.index(launcher)
        order[here], order[here + step] = order[here + step], order[here]
        self._preference.set_order(order)
        return True

    def ordered(self, shelves: Sequence[GameShelf]) -> list[GameShelf]:
        rank = {launcher: index for index, launcher in enumerate(self._order())}
        return sorted(shelves, key=lambda shelf: rank.get(shelf.launcher, len(rank)))

    def shown(self, shelves: Sequence[GameShelf]) -> list[GameShelf]:
        hidden = self._preference.hidden()
        return [shelf for shelf in self.ordered(shelves) if shelf.launcher not in hidden]

    def _order(self) -> list[str]:
        stored = [launcher for launcher in self._preference.order() if launcher in self._supported]
        return [*stored, *(launcher for launcher in self._supported if launcher not in stored)]
