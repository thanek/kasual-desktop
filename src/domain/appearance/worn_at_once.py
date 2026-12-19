"""One of a few looks Kasual Desktop offers, worn from the start and the moment it is chosen."""

from collections.abc import Callable, Sequence

from domain.appearance.look_choices import LookChoices, LookPreference


class WornAtOnce(LookChoices):
    def __init__(self, preference: LookPreference, looks: Sequence[str],
                 label: Callable[[str], str], wear: Callable[[str], None]) -> None:
        super().__init__(preference, looks, label)
        self._wear = wear
        wear(preference.chosen())

    def choose(self, look: str) -> None:
        super().choose(look)
        self._wear(look)
