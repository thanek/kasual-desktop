"""One of a few looks Kasual Desktop offers, the chosen one marked and kept."""

from collections.abc import Callable, Sequence
from typing import Generic, Protocol, TypeVar

from domain.shared.choice import Choice

Look = TypeVar("Look")


class LookPreference(Protocol[Look]):
    def chosen(self) -> Look: ...
    def set_chosen(self, look: Look) -> None: ...


class LookChoices(Generic[Look]):
    def __init__(self, preference: LookPreference[Look], looks: Sequence[Look],
                 label: Callable[[Look], str]) -> None:
        self._preference = preference
        self._looks = looks
        self._label = label

    def chosen(self) -> Look:
        return self._preference.chosen()

    def choices(self) -> list[Choice[Look]]:
        chosen = self.chosen()
        return [Choice(self._label(look), look, pickable=True, chosen=look == chosen)
                for look in self._looks]

    def choose(self, look: Look) -> None:
        self._preference.set_chosen(look)
