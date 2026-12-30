"""One of a few looks Kasual Desktop offers, worn from the start and the moment it is chosen."""

from collections.abc import Callable, Sequence

from domain.appearance.look_choices import Look, LookChoices, LookPreference


class WornAtOnce(LookChoices[Look]):
    def __init__(self, preference: LookPreference[Look], looks: Sequence[Look],
                 label: Callable[[Look], str], wear: Callable[[Look], None]) -> None:
        super().__init__(preference, looks, label)
        self._wear = wear
        wear(preference.chosen())

    def choose(self, look: Look) -> None:
        super().choose(look)
        self._wear(look)
