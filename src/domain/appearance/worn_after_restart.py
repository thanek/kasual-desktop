"""One of a few looks Kasual Desktop offers, chosen now and worn from the next start."""

from collections.abc import Callable, Sequence
from typing import Protocol

from domain.shared.choice import Choice


class LookPreference(Protocol):
    def chosen(self) -> str: ...
    def set_chosen(self, look: str) -> None: ...


class WornAfterRestart:
    def __init__(self, preference: LookPreference, looks: Sequence[str],
                 label: Callable[[str], str]) -> None:
        self._preference = preference
        self._looks = looks
        self._label = label
        self._worn = preference.chosen()

    @property
    def worn(self) -> str:
        return self._worn

    def choices(self) -> list[Choice[str]]:
        chosen = self._preference.chosen()
        return [Choice(self._label(look), look, pickable=True, chosen=look == chosen)
                for look in self._looks]

    def choose(self, look: str) -> None:
        self._preference.set_chosen(look)

    def awaits_restart(self) -> bool:
        return self._preference.chosen() != self._worn
