"""One of a few looks Kasual Desktop offers, the chosen one marked and kept."""

from collections.abc import Callable, Sequence
from typing import Protocol

from domain.shared.choice import Choice


class LookPreference(Protocol):
    def chosen(self) -> str: ...
    def set_chosen(self, look: str) -> None: ...


class LookChoices:
    def __init__(self, preference: LookPreference, looks: Sequence[str],
                 label: Callable[[str], str]) -> None:
        self._preference = preference
        self._looks = looks
        self._label = label

    def choices(self) -> list[Choice[str]]:
        chosen = self._preference.chosen()
        return [Choice(self._label(look), look, pickable=True, chosen=look == chosen)
                for look in self._looks]

    def choose(self, look: str) -> None:
        self._preference.set_chosen(look)
