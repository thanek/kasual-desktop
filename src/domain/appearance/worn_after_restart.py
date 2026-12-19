"""One of a few looks Kasual Desktop offers, chosen now and worn from the next start."""

from collections.abc import Callable, Sequence

from domain.appearance.look_choices import LookChoices, LookPreference


class WornAfterRestart(LookChoices):
    def __init__(self, preference: LookPreference, looks: Sequence[str],
                 label: Callable[[str], str]) -> None:
        super().__init__(preference, looks, label)
        self._worn = preference.chosen()

    @property
    def worn(self) -> str:
        return self._worn

    def awaits_restart(self) -> bool:
        return self._preference.chosen() != self._worn
