"""One of a few looks Kasual Desktop offers, chosen now and worn from the next start."""

from collections.abc import Callable, Sequence

from domain.appearance.look_choices import Look, LookChoices, LookPreference


class WornAfterRestart(LookChoices[Look]):
    def __init__(self, preference: LookPreference[Look], looks: Sequence[Look],
                 label: Callable[[Look], str]) -> None:
        super().__init__(preference, looks, label)
        self._worn = preference.chosen()

    @property
    def worn(self) -> Look:
        return self._worn

    def awaits_restart(self) -> bool:
        return self.chosen() != self._worn
